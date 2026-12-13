from __future__ import annotations

import datetime
from typing import Any

from database.db_manager import DatabaseManager
from services.auth_service import AuthService
from services.registry_service import compute_age, infer_relationship_category

class RBIHashIndexService:

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
        self.households: dict[str, dict[str, Any]] = {}
        self.residents: dict[str, dict[str, Any]] = {}
        self.sync()

    @staticmethod
    def _norm(key: str) -> str:
        return key.strip().upper()

    def sync(self) -> None:
        self.households.clear()
        self.residents.clear()

        with self.db.transaction() as conn:
            hh_rows = conn.execute(
                """
                SELECT h.*, p.name AS purok_name
                FROM households h
                JOIN puroks p ON h.purok_id = p.id
                """
            ).fetchall()

            hh_code_by_db_id: dict[int, str] = {}
            for row in hh_rows:
                h = dict(row)
                code = h["household_number"]
                hh_code_by_db_id[h["id"]] = code
                self.households[self._norm(code)] = {
                    "id": h["id"],
                    "household_code": code,
                    "details": h,
                    "members": [],
                    "assistance_history": [],
                }

            res_rows = conn.execute(
                """
                SELECT i.*, h.household_number, p.name AS purok_name
                FROM inhabitants i
                LEFT JOIN households h ON i.household_id = h.id
                LEFT JOIN puroks p ON h.purok_id = p.id
                """
            ).fetchall()

            res_id_by_db_id: dict[int, str] = {}
            for row in res_rows:
                r = dict(row)
                rid = r["rbi_id"]
                res_id_by_db_id[r["id"]] = rid
                hh_code = r.get("household_number") or (
                    hh_code_by_db_id.get(r["household_id"]) if r.get("household_id") else None
                )
                r["age"] = compute_age(r["birthdate"])
                self.residents[self._norm(rid)] = {
                    "id": r["id"],
                    "resident_id": rid,
                    "household_id": hh_code,
                    "details": r,
                    "vaccination_history": [],
                }
                if hh_code and self._norm(hh_code) in self.households:
                    self.households[self._norm(hh_code)]["members"].append(rid)

            vax_rows = conn.execute(
                "SELECT * FROM vaccination_records ORDER BY date_administered DESC, id DESC"
            ).fetchall()
            for row in vax_rows:
                v = dict(row)
                rid = res_id_by_db_id.get(v["inhabitant_id"])
                if rid and self._norm(rid) in self.residents:
                    self.residents[self._norm(rid)]["vaccination_history"].append(v)

            assist_rows = conn.execute(
                """
                SELECT ar.*, ap.title AS program_title,
                       COALESCE(ar.household_id, i.household_id, f.household_id) AS resolved_household_id
                FROM assistance_records ar
                JOIN assistance_programs ap ON ar.program_id = ap.id
                LEFT JOIN inhabitants i ON ar.inhabitant_id = i.id
                LEFT JOIN families f ON ar.family_id = f.id
                ORDER BY ar.date_given DESC, ar.id DESC
                """
            ).fetchall()
            for row in assist_rows:
                a = dict(row)
                hid = a.get("resolved_household_id")
                if hid and hid in hh_code_by_db_id:
                    hh_code = hh_code_by_db_id[hid]
                    self.households[self._norm(hh_code)]["assistance_history"].append(a)

    def lookup_household(self, household_code: str) -> dict[str, Any] | None:
        return self.households.get(self._norm(household_code))

    def lookup_resident(self, resident_id: str) -> dict[str, Any] | None:
        return self.residents.get(self._norm(resident_id))

    def is_duplicate_resident_id(self, resident_id: str) -> bool:
        return self._norm(resident_id) in self.residents

    def stats(self) -> dict[str, int]:
        return {
            "households_indexed": len(self.households),
            "residents_indexed": len(self.residents),
        }

    def search_residents_by_name(self, query: str) -> list[dict[str, Any]]:
        needle = query.strip().lower()
        if not needle:
            return []
        matches: list[dict[str, Any]] = []
        for entry in self.residents.values():
            d = entry["details"]
            full = f"{d.get('first_name', '')} {d.get('middle_name', '')} {d.get('last_name', '')}".lower()
            if needle in full:
                matches.append(entry)
        return matches

    def get_household_summary(self, actor: dict[str, Any], household_code: str) -> dict[str, Any] | None:
        hh = self.lookup_household(household_code)
        if not hh:
            return None
        can_view_vax = actor.get("role") in ("admin", "health_officer")
        member_records = [self.residents[self._norm(rid)] for rid in hh["members"] if self._norm(rid) in self.residents]
        vaccinations: list[dict[str, Any]] = []
        if can_view_vax:
            for m in member_records:
                for v in m["vaccination_history"]:
                    vaccinations.append(
                        {
                            **v,
                            "resident_id": m["resident_id"],
                            "resident_name": f"{m['details']['first_name']} {m['details']['last_name']}",
                        }
                    )
        return {
            "household": hh["details"],
            "members": [m["details"] for m in member_records],
            "vaccination_entries": vaccinations if can_view_vax else None,
            "assistance_history": list(hh["assistance_history"]),
        }

    def save_record(
        self,
        actor: dict[str, Any],
        action: str,
        household_id: str,
        resident_id: str,
        details: dict[str, Any] | None = None,
        vaccine: dict[str, Any] | None = None,
        assistance_entries: list[dict[str, Any]] | None = None,
    ) -> str:
        AuthService.require_role(actor, "admin", "staff", "health_officer")
        hh_code = (household_id or "").strip()
        res_id = (resident_id or "").strip()
        act = (action or "").strip().upper()
        det = details or {}

        if not hh_code or not res_id:
            return "Missing household or resident ID"

        hh_key = self._norm(hh_code)
        if hh_key not in self.households:
            return "Household not found"

        hh_entry = self.households[hh_key]
        res_key = self._norm(res_id)

        if act == "ADD":
            if res_key in self.residents:
                return "Duplicate resident ID"
            last_name = str(det.get("last_name", "")).strip()
            first_name = str(det.get("first_name", "")).strip()
            birthdate = str(det.get("birthdate", "")).strip()
            sex = str(det.get("sex", "")).strip()
            if not last_name or not first_name or not birthdate or sex not in ("Male", "Female"):
                return "Required RBI details are missing"

            age = compute_age(birthdate)
            rel_to_head = str(det.get("relationship_to_head", "Member")).strip() or "Member"
            rel_cat = infer_relationship_category(rel_to_head, det.get("relationship_category"))
            with self.db.transaction() as conn:
                cur = conn.execute(
                    """
                    INSERT INTO inhabitants (
                        rbi_id, last_name, first_name, middle_name, suffix, birthdate, sex,
                        civil_status, citizenship, occupation, contact_number, voter_status,
                        is_senior, household_id, relationship_to_head, relationship_category, residency_status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Active')
                    """,
                    (
                        res_id,
                        last_name,
                        first_name,
                        str(det.get("middle_name", "")).strip(),
                        str(det.get("suffix", "")).strip(),
                        birthdate,
                        sex,
                        str(det.get("civil_status", "Single")).strip(),
                        str(det.get("citizenship", "Filipino")).strip(),
                        str(det.get("occupation", "")).strip(),
                        str(det.get("contact_number", "")).strip(),
                        str(det.get("voter_status", "Unregistered")).strip(),
                        1 if age >= 60 else 0,
                        hh_entry["id"],
                        rel_to_head,
                        rel_cat,
                    ),
                )
                resident_db_id = int(cur.lastrowid)
                self._append_events(conn, actor, resident_db_id, hh_entry["id"], vaccine, assistance_entries)
                self.db.log_audit(
                    actor["id"],
                    actor["username"],
                    "SAVE_RECORD_ADD",
                    "Inhabitants",
                    res_id,
                    f"Added {res_id} to {hh_entry['household_code']}",
                    conn,
                )

        elif act == "UPDATE":
            if res_key not in self.residents:
                return "Resident not found"
            existing = self.residents[res_key]
            if self._norm(existing.get("household_id") or "") != hh_key:
                return "Household ID mismatch"

            cur_det = existing["details"]
            with self.db.transaction() as conn:
                conn.execute(
                    """
                    UPDATE inhabitants SET
                        last_name = ?, first_name = ?, middle_name = ?, birthdate = ?, sex = ?,
                        civil_status = ?, occupation = ?, contact_number = ?, updated_at = datetime('now')
                    WHERE id = ?
                    """,
                    (
                        str(det.get("last_name", cur_det["last_name"])).strip(),
                        str(det.get("first_name", cur_det["first_name"])).strip(),
                        str(det.get("middle_name", cur_det.get("middle_name", ""))).strip(),
                        str(det.get("birthdate", cur_det["birthdate"])).strip(),
                        str(det.get("sex", cur_det["sex"])).strip(),
                        str(det.get("civil_status", cur_det.get("civil_status", "Single"))).strip(),
                        str(det.get("occupation", cur_det.get("occupation", ""))).strip(),
                        str(det.get("contact_number", cur_det.get("contact_number", ""))).strip(),
                        existing["id"],
                    ),
                )
                self._append_events(conn, actor, existing["id"], hh_entry["id"], vaccine, assistance_entries)
                self.db.log_audit(
                    actor["id"],
                    actor["username"],
                    "SAVE_RECORD_UPDATE",
                    "Inhabitants",
                    res_id,
                    f"Updated {res_id} in {hh_entry['household_code']}",
                    conn,
                )
        else:
            return "Unknown action"

        self.sync()
        return "Record saved"

    def _append_events(
        self,
        conn: Any,
        actor: dict[str, Any],
        resident_db_id: int,
        household_db_id: int,
        vaccine: dict[str, Any] | None,
        assistance_entries: list[dict[str, Any]] | None,
    ) -> None:
        if vaccine and vaccine.get("vaccine_name") and actor.get("role") in ("admin", "health_officer"):
            conn.execute(
                """
                INSERT INTO vaccination_records (
                    inhabitant_id, vaccine_name, dose_number, date_administered, facility, lot_number, recorded_by
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    resident_db_id,
                    str(vaccine["vaccine_name"]).strip(),
                    str(vaccine.get("dose_number", "1st Dose")).strip(),
                    str(vaccine.get("date_administered", datetime.date.today().isoformat())).strip(),
                    str(vaccine.get("facility", "Brgy. Bayan Health Station")).strip(),
                    str(vaccine.get("lot_number", "")).strip(),
                    actor["id"],
                ),
            )

        if assistance_entries:
            prog_row = conn.execute("SELECT id FROM assistance_programs ORDER BY id ASC LIMIT 1").fetchone()
            default_pid = int(prog_row[0]) if prog_row else None
            for entry in assistance_entries:
                pid = entry.get("program_id") or default_pid
                relief_cat = (
                    "Calamity-Related Relief"
                    if entry.get("relief_category") == "Calamity-Related Relief"
                    else "Regular Program"
                )
                if not pid:
                    cur = conn.execute(
                        "INSERT INTO assistance_programs (title, category, start_date) VALUES (?, ?, ?)",
                        (
                            entry.get("program_title", "Barangay Assistance Program"),
                            relief_cat,
                            entry.get("date_given", datetime.date.today().isoformat()),
                        ),
                    )
                    pid = int(cur.lastrowid)
                    default_pid = pid
                conn.execute(
                    """
                    INSERT INTO assistance_records (
                        program_id, household_id, assistance_type, relief_category,
                        amount_or_value, date_given, remarks, recorded_by
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        pid,
                        household_db_id,
                        str(entry.get("assistance_type", "Community Relief")).strip(),
                        relief_cat,
                        str(entry.get("amount_or_value", "Standard Relief")).strip(),
                        str(entry.get("date_given", datetime.date.today().isoformat())).strip(),
                        str(entry.get("remarks", "")).strip(),
                        actor["id"],
                    ),
                )
