from __future__ import annotations

import csv
import html
import io
from typing import Any

from database.db_manager import DatabaseManager
from services.auth_service import AuthService
from services.registry_service import RegistryService, compute_age

class CommunityService:

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
        self.registry = RegistryService(db)

    def create_program(self, actor: dict[str, Any], title: str, category: str, budget: float, start_date: str) -> int:
        AuthService.require_role(actor, "admin", "staff")
        with self.db.transaction() as conn:
            cur = conn.execute(
                "INSERT INTO assistance_programs (title, category, budget, start_date) VALUES (?, ?, ?, ?)",
                (title.strip(), category.strip(), float(budget), start_date),
            )
            pid = int(cur.lastrowid)
            self.db.log_audit(actor["id"], actor["username"], "CREATE_PROGRAM", "Community Assistance", pid, title, conn)
            return pid

    def list_programs(self) -> list[dict[str, Any]]:
        with self.db.transaction() as conn:
            rows = conn.execute("SELECT * FROM assistance_programs ORDER BY id DESC").fetchall()
            return [dict(r) for r in rows]

    def list_assistance(self) -> list[dict[str, Any]]:
        with self.db.transaction() as conn:
            rows = conn.execute(
                """
                SELECT ar.*, ap.title AS program_title, h.household_number,
                       i.rbi_id, i.first_name || ' ' || i.last_name AS inhabitant_name
                FROM assistance_records ar
                JOIN assistance_programs ap ON ar.program_id = ap.id
                LEFT JOIN households h ON ar.household_id = h.id
                LEFT JOIN inhabitants i ON ar.inhabitant_id = i.id
                ORDER BY ar.date_given DESC, ar.id DESC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def record_assistance(
        self,
        actor: dict[str, Any],
        program_id: int,
        assistance_type: str,
        amount_or_value: str,
        date_given: str,
        inhabitant_id: int | None = None,
        family_id: int | None = None,
        household_id: int | None = None,
        remarks: str = "",
        relief_category: str = "Regular Program",
    ) -> int:
        AuthService.require_role(actor, "admin", "staff")
        if not any([inhabitant_id, family_id, household_id]):
            raise ValueError("Select a beneficiary inhabitant, family, or household.")
        cat = "Calamity-Related Relief" if relief_category == "Calamity-Related Relief" else "Regular Program"
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO assistance_records (
                    program_id, inhabitant_id, family_id, household_id, assistance_type,
                    relief_category, amount_or_value, date_given, remarks, recorded_by
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (program_id, inhabitant_id, family_id, household_id, assistance_type.strip(), cat, amount_or_value.strip(), date_given, remarks.strip(), actor["id"]),
            )
            aid = int(cur.lastrowid)
            self.db.log_audit(actor["id"], actor["username"], "RECORD_ASSISTANCE", "Community Assistance", aid, f"{assistance_type} ({cat}: {amount_or_value})", conn)
            return aid

    def record_vaccination(
        self,
        actor: dict[str, Any],
        inhabitant_id: int,
        vaccine_name: str,
        dose_number: str,
        date_administered: str,
        facility: str = "Barangay Health Station",
        lot_number: str = "",
    ) -> int:
        AuthService.require_role(actor, "admin", "health_officer")
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO vaccination_records (
                    inhabitant_id, vaccine_name, dose_number, date_administered, facility, lot_number, recorded_by
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (inhabitant_id, vaccine_name.strip(), dose_number.strip(), date_administered, facility.strip(), lot_number.strip(), actor["id"]),
            )
            vid = int(cur.lastrowid)
            self.db.log_audit(actor["id"], actor["username"], "RECORD_VACCINATION", "Health & Vaccination", vid, f"{vaccine_name} ({dose_number})", conn)
            return vid

    def list_vaccinations(self, actor: dict[str, Any]) -> list[dict[str, Any]]:
        AuthService.require_role(actor, "admin", "health_officer")
        with self.db.transaction() as conn:
            rows = conn.execute(
                """
                SELECT v.*, i.rbi_id, i.first_name || ' ' || i.last_name AS inhabitant_name
                FROM vaccination_records v
                JOIN inhabitants i ON v.inhabitant_id = i.id
                ORDER BY v.date_administered DESC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def record_death(
        self,
        actor: dict[str, Any],
        is_resident: bool,
        date_of_death: str,
        place_of_death: str,
        cause_of_death: str,
        informant_name: str,
        inhabitant_id: int | None = None,
        deceased_name: str = "",
        sex: str = "Male",
        birthdate: str = "",
        burial_permit_no: str = "",
    ) -> int:
        AuthService.require_role(actor, "admin", "staff", "health_officer")
        with self.db.transaction() as conn:
            if is_resident:
                if not inhabitant_id:
                    raise ValueError("inhabitant_id is required for resident death cases.")
                res = conn.execute("SELECT * FROM inhabitants WHERE id = ?", (inhabitant_id,)).fetchone()
                if not res:
                    raise ValueError("Resident profile not found.")
                deceased_name = f"{res['first_name']} {res['last_name']}"
                sex = res["sex"]
                birthdate = res["birthdate"]
                age = compute_age(birthdate, date_of_death)
                conn.execute(
                    "UPDATE inhabitants SET residency_status = 'Deceased', updated_at = datetime('now') WHERE id = ?",
                    (inhabitant_id,),
                )
            else:
                if not deceased_name.strip():
                    raise ValueError("deceased_name is required for non-resident cases.")
                age = compute_age(birthdate, date_of_death) if birthdate else 0

            cur = conn.execute(
                """
                INSERT INTO death_registry (
                    inhabitant_id, is_resident, deceased_name, sex, birthdate, date_of_death,
                    age_at_death, place_of_death, cause_of_death, informant_name, burial_permit_no, recorded_by
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    inhabitant_id if is_resident else None,
                    1 if is_resident else 0,
                    deceased_name.strip(),
                    sex,
                    birthdate,
                    date_of_death,
                    age,
                    place_of_death.strip(),
                    cause_of_death.strip(),
                    informant_name.strip(),
                    burial_permit_no.strip(),
                    actor["id"],
                ),
            )
            did = int(cur.lastrowid)
            self.db.log_audit(actor["id"], actor["username"], "RECORD_DEATH", "Death Registry", did, f"Logged death: {deceased_name}", conn)
            return did

    def generate_form_a_html(self, household_number: str) -> str:
        with self.db.transaction() as conn:
            profile = dict(conn.execute("SELECT * FROM barangay_profile WHERE id = 1").fetchone())
            hh = conn.execute(
                """
                SELECT h.*, p.name AS purok_name
                FROM households h JOIN puroks p ON h.purok_id = p.id
                WHERE upper(h.household_number) = upper(?)
                """,
                (household_number.strip(),),
            ).fetchone()
            if not hh:
                raise ValueError(f"Household {household_number} not found.")
            members = conn.execute(
                """
                SELECT i.*, f.family_code, f.family_name
                FROM inhabitants i
                LEFT JOIN families f ON i.family_id = f.id
                WHERE i.household_id = ? AND i.residency_status = 'Active'
                ORDER BY COALESCE(f.id, 999999) ASC, CASE WHEN lower(i.relationship_to_head)='head' THEN 0 ELSE 1 END, i.last_name ASC
                """,
                (hh["id"],),
            ).fetchall()

        trs: list[str] = []
        last_fam = None
        for idx, m in enumerate(members):
            cur_fam = m["family_id"]
            if idx > 0 and cur_fam != last_fam:
                trs.append("<tr><td colspan='8' style='height:18px;background:#f8fafc;'></td></tr>")
            last_fam = cur_fam
            rel_label = f"{m['relationship_to_head']} ({m['relationship_category']})"
            trs.append(
                f"<tr><td>{html.escape(m['rbi_id'])}</td><td>{html.escape(m['last_name'])}</td>"
                f"<td>{html.escape(m['first_name'])}</td><td>{html.escape(m['birthdate'])}</td>"
                f"<td>{html.escape(m['sex'])}</td><td>{html.escape(m['civil_status'])}</td>"
                f"<td>{html.escape(rel_label)}</td><td>{html.escape(m['occupation'] or '-')}</td></tr>"
            )
        addr_zip = f"{profile['address']} {profile.get('zip_code', '')}".strip()
        return (
            f"<!doctype html><html><head><meta charset='utf-8'><title>RBI Form A — {html.escape(hh['household_number'])}</title>"
            f"<style>body{{font-family:Calibri,Arial,sans-serif;margin:28px;color:#0f172a}}table{{width:100%;border-collapse:collapse;margin-top:14px}}th,td{{border:1px solid #334155;padding:6px 8px;font-size:12px}}th{{background:#e6f4f1}}.sig{{margin-top:36px;display:flex;justify-content:space-between}}</style></head>"
            f"<body><h3 style='margin:0'>{html.escape(profile['barangay_name'])} — {html.escape(profile['municipality_city'])}, {html.escape(profile['province'])}</h3>"
            f"<p style='margin:4px 0 12px;font-size:12px'>{html.escape(addr_zip)} | RBI FORM A (Revised 2024) — Household Record</p>"
            f"<p style='font-size:13px'><strong>Household No.:</strong> {html.escape(hh['household_number'])} &nbsp;|&nbsp; <strong>Purok:</strong> {html.escape(hh['purok_name'])} &nbsp;|&nbsp; <strong>Address:</strong> {html.escape(hh['address'])}</p>"
            f"<table><thead><tr><th>RBI ID</th><th>Last Name</th><th>First Name</th><th>Birthdate</th><th>Sex</th><th>Civil Status</th><th>Relationship (Group)</th><th>Occupation</th></tr></thead>"
            f"<tbody>{''.join(trs) or '<tr><td colspan=8>No active members recorded.</td></tr>'}</tbody></table>"
            f"<div class='sig'><div><strong>Prepared by:</strong><br><br><u>{html.escape(profile.get('secretary_name', 'GABRELITA S. COMILING'))}</u><br>Barangay Secretary</div>"
            f"<div><strong>Certified by:</strong><br><br><u>{html.escape(profile.get('captain_name', 'FELIMON C. CUYNO, JR.'))}</u><br>Punong Barangay</div></div></body></html>"
        )

    def generate_form_c_html(self) -> str:
        with self.db.transaction() as conn:
            profile = dict(conn.execute("SELECT * FROM barangay_profile WHERE id = 1").fetchone())
            rows = conn.execute(
                """
                SELECT p.name,
                    COUNT(DISTINCT CASE WHEN h.status='active' THEN h.id END) AS households,
                    COUNT(DISTINCT CASE WHEN f.status='active' THEN f.id END) AS families,
                    COUNT(DISTINCT CASE WHEN i.residency_status='Active' THEN i.id END) AS population
                FROM puroks p
                LEFT JOIN households h ON h.purok_id = p.id
                LEFT JOIN families f ON f.household_id = h.id
                LEFT JOIN inhabitants i ON i.household_id = h.id
                GROUP BY p.id ORDER BY p.name COLLATE NOCASE ASC
                """
            ).fetchall()

        trs = "".join(
            f"<tr><td>{html.escape(r['name'])}</td><td>{r['households']}</td><td>{r['families']}</td><td>{r['population']}</td></tr>"
            for r in rows
        )
        addr_zip = f"{profile['address']} {profile.get('zip_code', '')}".strip()
        return (
            f"<!doctype html><html><head><meta charset='utf-8'><title>RBI Form C</title>"
            f"<style>body{{font-family:Calibri,Arial,sans-serif;margin:28px;color:#0f172a}}table{{width:100%;border-collapse:collapse;margin-top:14px}}th,td{{border:1px solid #334155;padding:7px 10px;font-size:13px}}th{{background:#e6f4f1}}.sig{{margin-top:36px;display:flex;justify-content:space-between}}</style></head>"
            f"<body><h2 style='margin:0'>{html.escape(profile['barangay_name'])} — RBI FORM C (Population Summary)</h2>"
            f"<p style='margin:4px 0 12px;font-size:12px'>{html.escape(profile['municipality_city'])}, {html.escape(profile['province'])} · {html.escape(addr_zip)}</p>"
            f"<table><thead><tr><th>Purok</th><th>Households</th><th>Families</th><th>Active Population</th></tr></thead>"
            f"<tbody>{trs}</tbody></table>"
            f"<div class='sig'><div><strong>Prepared by:</strong><br><br><u>{html.escape(profile.get('secretary_name', 'GABRELITA S. COMILING'))}</u><br>Barangay Secretary</div>"
            f"<div><strong>Certified by:</strong><br><br><u>{html.escape(profile.get('captain_name', 'FELIMON C. CUYNO, JR.'))}</u><br>Punong Barangay</div></div></body></html>"
        )

    def import_inhabitants_csv(self, actor: dict[str, Any], csv_text: str) -> dict[str, Any]:
        AuthService.require_role(actor, "admin", "staff")
        reader = csv.DictReader(io.StringIO(csv_text.strip()))
        imported = 0
        errors: list[str] = []
        for idx, row in enumerate(reader, start=2):
            try:
                self.registry.register_inhabitant(actor, row)
                imported += 1
            except Exception as exc:
                errors.append(f"Row {idx}: {exc}")
        return {"imported": imported, "errors": errors}

    def export_inhabitants_csv(self) -> str:
        rows = self.registry.search_inhabitants()
        buf = io.StringIO()
        headers = ["rbi_id", "last_name", "first_name", "birthdate", "sex", "civil_status", "household_number", "purok_name", "residency_status"]
        writer = csv.DictWriter(buf, fieldnames=headers, extrasaction="ignore")
        writer.writeheader()
        for r in rows:
            safe = {}
            for h in headers:
                val = "" if r.get(h) is None else str(r.get(h))
                if val and val[0] in ("=", "+", "-", "@"):
                    val = "'" + val
                safe[h] = val
            writer.writerow(safe)
        return buf.getvalue()
