from __future__ import annotations

import datetime
from typing import Any

from database.db_manager import DatabaseManager
from services.auth_service import AuthService

def compute_age(birthdate: str, as_of: str | None = None) -> int:
    try:
        dob = datetime.date.fromisoformat(birthdate[:10])
        ref = datetime.date.fromisoformat(as_of[:10]) if as_of else datetime.date.today()
        age = ref.year - dob.year - ((ref.month, ref.day) < (dob.month, dob.day))
        return max(0, age)
    except ValueError:
        return 0

EXTENDED_RELATIONS = {
    "parent", "mother", "father", "grandparent", "grandchild", "sibling",
    "brother", "sister", "in-law", "son-in-law", "daughter-in-law",
    "aunt", "uncle", "niece", "nephew", "cousin", "relative",
}
NON_RELATIVE_RELATIONS = {
    "boarder", "lodger", "tenant", "helper", "kasambahay", "domestic helper", "friend", "non-relative",
}

def infer_relationship_category(relationship: str, explicit: str | None = None) -> str:
    if explicit in ("Nuclear", "Extended", "Non-Relative"):
        return explicit
    rel = (relationship or "").strip().lower()
    if any(k in rel for k in NON_RELATIVE_RELATIONS):
        return "Non-Relative"
    if any(k in rel for k in EXTENDED_RELATIONS):
        return "Extended"
    return "Nuclear"

class RegistryService:

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def list_puroks(self) -> list[dict[str, Any]]:
        with self.db.transaction() as conn:
            rows = conn.execute("SELECT * FROM puroks ORDER BY name COLLATE NOCASE ASC").fetchall()
            return [dict(r) for r in rows]

    def create_household(
        self,
        actor: dict[str, Any],
        purok_id: int,
        address: str,
        household_number: str = "",
        house_ownership: str = "Owned",
        water_source: str = "Level III (Piped)",
        toilet_facility: str = "Water-Sealed",
        electricity: bool = True,
    ) -> dict[str, Any]:
        AuthService.require_role(actor, "admin", "staff")
        if not address.strip():
            raise ValueError("Household address is required.")
        with self.db.transaction() as conn:
            if not household_number.strip():
                cnt = conn.execute("SELECT COUNT(*) FROM households WHERE purok_id = ?", (purok_id,)).fetchone()[0] + 1
                household_number = f"HH-{purok_id:02d}-{cnt:03d}"
            cur = conn.execute(
                """
                INSERT INTO households (household_number, purok_id, address, house_ownership, water_source, toilet_facility, electricity)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (household_number.strip(), purok_id, address.strip(), house_ownership, water_source, toilet_facility, 1 if electricity else 0),
            )
            hid = cur.lastrowid
            self.db.log_audit(actor["id"], actor["username"], "CREATE_HOUSEHOLD", "Households", household_number, f"Created {address}", conn)
            return dict(conn.execute("SELECT * FROM households WHERE id = ?", (hid,)).fetchone())

    def list_households(self, purok_id: int | None = None, query: str = "") -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if purok_id:
            clauses.append("h.purok_id = ?")
            params.append(purok_id)
        if query.strip():
            like = f"%{query.strip()}%"
            clauses.append("(h.household_number LIKE ? OR h.address LIKE ? OR p.name LIKE ?)")
            params.extend([like, like, like])
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.db.transaction() as conn:
            rows = conn.execute(
                f"""
                SELECT h.*, p.name AS purok_name,
                    (SELECT COUNT(*) FROM families f WHERE f.household_id = h.id AND f.status = 'active') AS family_count,
                    (SELECT COUNT(*) FROM inhabitants i WHERE i.household_id = h.id AND i.residency_status = 'Active') AS member_count
                FROM households h
                JOIN puroks p ON h.purok_id = p.id
                {where_sql}
                ORDER BY p.id ASC, h.household_number ASC
                """,
                params,
            ).fetchall()
            return [dict(r) for r in rows]

    def create_family(
        self,
        actor: dict[str, Any],
        family_name: str,
        household_id: int | None,
        monthly_income: float = 0.0,
        family_code: str = "",
        notes: str = "",
    ) -> dict[str, Any]:
        AuthService.require_role(actor, "admin", "staff")
        if not family_name.strip():
            raise ValueError("Family name is required.")
        with self.db.transaction() as conn:
            if not family_code.strip():
                cnt = conn.execute("SELECT COUNT(*) FROM families").fetchone()[0] + 1
                family_code = f"FAM-{cnt:03d}"
            cur = conn.execute(
                "INSERT INTO families (family_code, household_id, family_name, monthly_income, notes) VALUES (?, ?, ?, ?, ?)",
                (family_code.strip(), household_id, family_name.strip(), float(monthly_income), notes.strip()),
            )
            fid = cur.lastrowid
            self.db.log_audit(actor["id"], actor["username"], "CREATE_FAMILY", "Families", family_code, f"Created {family_name}", conn)
            return dict(conn.execute("SELECT * FROM families WHERE id = ?", (fid,)).fetchone())

    def list_families(self, household_id: int | None = None) -> list[dict[str, Any]]:
        with self.db.transaction() as conn:
            if household_id:
                rows = conn.execute(
                    """
                    SELECT f.*, h.household_number,
                        (SELECT COUNT(*) FROM inhabitants i WHERE i.family_id = f.id AND i.residency_status = 'Active') AS member_count
                    FROM families f
                    LEFT JOIN households h ON f.household_id = h.id
                    WHERE f.household_id = ?
                    ORDER BY f.family_code ASC
                    """,
                    (household_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT f.*, h.household_number,
                        (SELECT COUNT(*) FROM inhabitants i WHERE i.family_id = f.id AND i.residency_status = 'Active') AS member_count
                    FROM families f
                    LEFT JOIN households h ON f.household_id = h.id
                    ORDER BY f.family_code ASC
                    """
                ).fetchall()
            return [dict(r) for r in rows]

    def register_inhabitant(self, actor: dict[str, Any], data: dict[str, Any]) -> dict[str, Any]:
        AuthService.require_role(actor, "admin", "staff")
        last_name = str(data.get("last_name", "")).strip()
        first_name = str(data.get("first_name", "")).strip()
        birthdate = str(data.get("birthdate", "")).strip()
        sex = str(data.get("sex", "")).strip()
        if not last_name or not first_name or not birthdate or sex not in ("Male", "Female"):
            raise ValueError("last_name, first_name, birthdate, and valid sex ('Male'/'Female') are required.")

        with self.db.transaction() as conn:
            custom_rbi_id = str(data.get("rbi_id", "")).strip()
            if custom_rbi_id:
                if conn.execute("SELECT 1 FROM inhabitants WHERE upper(rbi_id) = upper(?)", (custom_rbi_id,)).fetchone():
                    raise ValueError(f"Duplicate resident ID: {custom_rbi_id}")
                rbi_id = custom_rbi_id
            else:
                year = datetime.date.today().year
                seq = conn.execute("SELECT COUNT(*) FROM inhabitants").fetchone()[0] + 1
                while True:
                    rbi_id = f"RBI-{year}-{seq:04d}"
                    if not conn.execute("SELECT 1 FROM inhabitants WHERE rbi_id = ?", (rbi_id,)).fetchone():
                        break
                    seq += 1

            age = compute_age(birthdate)
            household_id = data.get("household_id")
            family_id = data.get("family_id")
            status = data.get("residency_status") or ("Active" if household_id else "Unassigned")
            rel_to_head = str(data.get("relationship_to_head", "Member")).strip() or "Member"
            rel_cat = infer_relationship_category(rel_to_head, data.get("relationship_category"))

            cur = conn.execute(
                """
                INSERT INTO inhabitants (
                    rbi_id, last_name, first_name, middle_name, suffix, birthdate, sex,
                    civil_status, citizenship, occupation, contact_number, voter_status,
                    is_pwd, is_senior, is_solo_parent, is_4ps, is_ofw,
                    household_id, family_id, relationship_to_head, relationship_category, residency_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rbi_id,
                    last_name,
                    first_name,
                    str(data.get("middle_name", "")).strip(),
                    str(data.get("suffix", "")).strip(),
                    birthdate,
                    sex,
                    str(data.get("civil_status", "Single")).strip(),
                    str(data.get("citizenship", "Filipino")).strip(),
                    str(data.get("occupation", "")).strip(),
                    str(data.get("contact_number", "")).strip(),
                    str(data.get("voter_status", "Unregistered")).strip(),
                    1 if data.get("is_pwd") else 0,
                    1 if (data.get("is_senior") or age >= 60) else 0,
                    1 if data.get("is_solo_parent") else 0,
                    1 if data.get("is_4ps") else 0,
                    1 if data.get("is_ofw") else 0,
                    household_id,
                    family_id,
                    rel_to_head,
                    rel_cat,
                    status,
                ),
            )
            iid = cur.lastrowid
            if family_id and rel_to_head.lower() == "head":
                conn.execute("UPDATE families SET head_inhabitant_id = ? WHERE id = ?", (iid, family_id))
            self.db.log_audit(actor["id"], actor["username"], "CREATE_INHABITANT", "Inhabitants", rbi_id, f"Registered {first_name} {last_name}", conn)
            return dict(conn.execute("SELECT * FROM inhabitants WHERE id = ?", (iid,)).fetchone())

    def search_inhabitants(self, query: str = "", status: str = "") -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if query.strip():
            like = f"%{query.strip()}%"
            clauses.append("(i.rbi_id LIKE ? OR i.last_name LIKE ? OR i.first_name LIKE ?)")
            params.extend([like, like, like])
        if status.strip():
            clauses.append("i.residency_status = ?")
            params.append(status.strip())
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.db.transaction() as conn:
            rows = conn.execute(
                f"""
                SELECT i.*, h.household_number, p.name AS purok_name, f.family_code, f.family_name
                FROM inhabitants i
                LEFT JOIN households h ON i.household_id = h.id
                LEFT JOIN puroks p ON h.purok_id = p.id
                LEFT JOIN families f ON i.family_id = f.id
                {where_sql}
                ORDER BY i.last_name ASC, i.first_name ASC
                """,
                params,
            ).fetchall()
            return [dict(r) for r in rows]

    def record_transfer(
        self,
        actor: dict[str, Any],
        transfer_type: str,
        subject_id: int,
        reason: str,
        transfer_date: str,
        is_external: bool = False,
        to_household_id: int | None = None,
        to_family_id: int | None = None,
        to_purok_id: int | None = None,
        destination_external: str = "",
    ) -> dict[str, Any]:
        AuthService.require_role(actor, "admin", "staff")
        if transfer_type not in ("resident", "family", "household"):
            raise ValueError("Invalid transfer_type.")
        if not reason.strip():
            raise ValueError("Transfer reason is required.")
        if is_external and not destination_external.strip():
            raise ValueError("External destination is required.")

        with self.db.transaction() as conn:
            if transfer_type == "resident":
                res = conn.execute(
                    "SELECT i.*, h.purok_id FROM inhabitants i LEFT JOIN households h ON i.household_id = h.id WHERE i.id = ?",
                    (subject_id,),
                ).fetchone()
                if not res:
                    raise ValueError("Resident not found.")
                subject_name = f"{res['first_name']} {res['last_name']}"
                if is_external:
                    conn.execute(
                        "UPDATE inhabitants SET household_id = NULL, family_id = NULL, residency_status = 'Transferred Out', updated_at = datetime('now') WHERE id = ?",
                        (subject_id,),
                    )
                    resolved_purok = None
                else:
                    if not to_household_id:
                        raise ValueError("to_household_id is required for internal transfer.")
                    target_hh = conn.execute("SELECT purok_id FROM households WHERE id = ?", (to_household_id,)).fetchone()
                    if not target_hh:
                        raise ValueError("Target household not found.")
                    resolved_purok = target_hh["purok_id"]
                    conn.execute(
                        "UPDATE inhabitants SET household_id = ?, family_id = ?, residency_status = 'Active', updated_at = datetime('now') WHERE id = ?",
                        (to_household_id, to_family_id, subject_id),
                    )
                cur = conn.execute(
                    """
                    INSERT INTO transfers (
                        transfer_type, subject_id, subject_name, from_purok_id, from_household_id, from_family_id,
                        to_purok_id, to_household_id, to_family_id, destination_external, reason, transfer_date, recorded_by
                    ) VALUES ('resident', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        subject_id, subject_name, res["purok_id"], res["household_id"], res["family_id"],
                        resolved_purok, None if is_external else to_household_id, None if is_external else to_family_id,
                        destination_external.strip() if is_external else "", reason.strip(), transfer_date, actor["id"],
                    ),
                )
            elif transfer_type == "family":
                fam = conn.execute(
                    "SELECT f.*, h.purok_id FROM families f LEFT JOIN households h ON f.household_id = h.id WHERE f.id = ?",
                    (subject_id,),
                ).fetchone()
                if not fam:
                    raise ValueError("Family not found.")
                subject_name = f"{fam['family_name']} ({fam['family_code']})"
                if is_external:
                    conn.execute("UPDATE families SET household_id = NULL, status = 'transferred' WHERE id = ?", (subject_id,))
                    conn.execute(
                        "UPDATE inhabitants SET household_id = NULL, residency_status = 'Transferred Out' WHERE family_id = ? AND residency_status != 'Deceased'",
                        (subject_id,),
                    )
                    resolved_purok = None
                else:
                    if not to_household_id:
                        raise ValueError("to_household_id is required.")
                    target_hh = conn.execute("SELECT purok_id FROM households WHERE id = ?", (to_household_id,)).fetchone()
                    resolved_purok = target_hh["purok_id"]
                    conn.execute("UPDATE families SET household_id = ?, status = 'active' WHERE id = ?", (to_household_id, subject_id))
                    conn.execute(
                        "UPDATE inhabitants SET household_id = ?, residency_status = 'Active' WHERE family_id = ? AND residency_status != 'Deceased'",
                        (to_household_id, subject_id),
                    )
                cur = conn.execute(
                    """
                    INSERT INTO transfers (
                        transfer_type, subject_id, subject_name, from_purok_id, from_household_id, from_family_id,
                        to_purok_id, to_household_id, to_family_id, destination_external, reason, transfer_date, recorded_by
                    ) VALUES ('family', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        subject_id, subject_name, fam["purok_id"], fam["household_id"], fam["id"],
                        resolved_purok, None if is_external else to_household_id, fam["id"],
                        destination_external.strip() if is_external else "", reason.strip(), transfer_date, actor["id"],
                    ),
                )
            else:
                hh = conn.execute("SELECT * FROM households WHERE id = ?", (subject_id,)).fetchone()
                if not hh:
                    raise ValueError("Household not found.")
                subject_name = hh["household_number"]
                if is_external:
                    conn.execute("UPDATE households SET status = 'archived' WHERE id = ?", (subject_id,))
                    conn.execute("UPDATE families SET status = 'transferred' WHERE household_id = ?", (subject_id,))
                    conn.execute(
                        "UPDATE inhabitants SET residency_status = 'Transferred Out' WHERE household_id = ? AND residency_status != 'Deceased'",
                        (subject_id,),
                    )
                else:
                    if not to_purok_id:
                        raise ValueError("to_purok_id is required for internal household relocation.")
                    conn.execute("UPDATE households SET purok_id = ? WHERE id = ?", (to_purok_id, subject_id))
                cur = conn.execute(
                    """
                    INSERT INTO transfers (
                        transfer_type, subject_id, subject_name, from_purok_id, from_household_id,
                        to_purok_id, to_household_id, destination_external, reason, transfer_date, recorded_by
                    ) VALUES ('household', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        subject_id, subject_name, hh["purok_id"], hh["id"],
                        None if is_external else to_purok_id, None if is_external else hh["id"],
                        destination_external.strip() if is_external else "", reason.strip(), transfer_date, actor["id"],
                    ),
                )
            tid = cur.lastrowid
            self.db.log_audit(actor["id"], actor["username"], "RECORD_TRANSFER", "Transfers", tid, f"{transfer_type} {subject_name}", conn)
            return dict(conn.execute("SELECT * FROM transfers WHERE id = ?", (tid,)).fetchone())

    def dashboard_summary(self) -> dict[str, Any]:
        with self.db.transaction() as conn:
            active_pop = conn.execute("SELECT COUNT(*) FROM inhabitants WHERE residency_status = 'Active'").fetchone()[0]
            total_profiles = conn.execute("SELECT COUNT(*) FROM inhabitants").fetchone()[0]
            households = conn.execute("SELECT COUNT(*) FROM households WHERE status = 'active'").fetchone()[0]
            families = conn.execute("SELECT COUNT(*) FROM families WHERE status = 'active'").fetchone()[0]
            puroks = conn.execute("SELECT COUNT(*) FROM puroks").fetchone()[0]
            return {
                "active_population": active_pop,
                "total_profiles": total_profiles,
                "households": households,
                "families": families,
                "puroks": puroks,
            }
