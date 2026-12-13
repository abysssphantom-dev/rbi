from __future__ import annotations

import contextlib
import datetime
import os
import shutil
import sqlite3
from pathlib import Path
from typing import Any, Iterator

REQUIRED_TABLES = {"users", "puroks", "households", "families", "inhabitants"}

BARANGAY_BAYAN_DEFAULTS: dict[str, str] = {
    "barangay_name": "Barangay Bayan",
    "municipality_city": "Municipality of Marihatag",
    "province": "Province of Surigao del Sur",
    "region": "Region XIII (Caraga)",
    "zip_code": "8306",
    "contact_number": "09288133750",
    "email": "barangaybayan@gmail.com",
    "address": "Purok Durian, Bayan, Marihatag, Surigao del Sur",
    "captain_name": "FELIMON C. CUYNO, JR.",
    "secretary_name": "GABRELITA S. COMILING",
    "treasurer_name": "",
    "seal_tagline": "Serving with Integrity & Excellence",
    "about_summary": (
        "Our Mission, Vision, and Core Values reflect our commitment to transparent governance, "
        "responsive public service, community unity, and sustainable development for a peaceful "
        "and progressive Barangay Bayan."
    ),
    "mission": (
        "To provide efficient, transparent, inclusive, and responsive barangay governance through "
        "quality public services, responsible resource management, active citizen participation, and "
        "sustainable community development. We are committed to promoting peace and order, public "
        "health, education, environmental protection, social welfare, and disaster preparedness while "
        "ensuring that every resident is treated with dignity, fairness, and respect."
    ),
    "vision": (
        "A peaceful, progressive, resilient, environmentally sustainable, and united Barangay Bayan "
        "where every resident enjoys equal opportunities, accessible public services, a safe and "
        "healthy environment, and an improved quality of life under transparent, accountable, and "
        "participatory local governance."
    ),
    "core_values": (
        "The Barangay Government of Bayan upholds integrity, transparency, accountability, and "
        "excellence in public service. We promote unity, cooperation, equality, inclusivity, and "
        "active community participation through the spirit of bayanihan. Guided by responsible "
        "leadership, environmental stewardship, peace, and resilience, we are committed to protecting "
        "the welfare of every resident and building a progressive, sustainable, and empowered Barangay Bayan."
    ),
}

class DatabaseManager:

    def __init__(self, db_path: str | Path = "data/rbi.db", seed_demo: bool = False) -> None:
        self.db_path = Path(db_path).resolve()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.backups_dir = self.db_path.parent / "backups"
        self.backups_dir.mkdir(parents=True, exist_ok=True)
        self.seed_demo = seed_demo
        self.initialize()

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        return conn

    @contextlib.contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        conn = self.connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self) -> None:
        with self.transaction() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    password_hash TEXT NOT NULL,
                    full_name TEXT NOT NULL,
                    role TEXT NOT NULL CHECK (role IN ('admin', 'staff', 'health_officer')),
                    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'inactive')),
                    created_at TEXT NOT NULL DEFAULT (datetime('now')),
                    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
                );

                CREATE TABLE IF NOT EXISTS puroks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    leader_name TEXT DEFAULT '',
                    description TEXT DEFAULT '',
                    created_at TEXT NOT NULL DEFAULT (datetime('now'))
                );

                CREATE TABLE IF NOT EXISTS households (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    household_number TEXT NOT NULL UNIQUE,
                    purok_id INTEGER NOT NULL,
                    address TEXT NOT NULL,
                    house_ownership TEXT NOT NULL DEFAULT 'Owned',
                    water_source TEXT NOT NULL DEFAULT 'Level III (Piped)',
                    toilet_facility TEXT NOT NULL DEFAULT 'Water-Sealed',
                    electricity INTEGER NOT NULL DEFAULT 1,
                    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'vacant', 'archived')),
                    notes TEXT DEFAULT '',
                    household_name TEXT DEFAULT '',
                    household_type TEXT DEFAULT 'Nuclear / Single Family',
                    household_unit TEXT DEFAULT 'Single House',
                    monthly_income REAL NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL DEFAULT (datetime('now')),
                    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                    FOREIGN KEY (purok_id) REFERENCES puroks(id) ON DELETE RESTRICT
                );

                CREATE TABLE IF NOT EXISTS families (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    family_code TEXT NOT NULL UNIQUE,
                    household_id INTEGER,
                    head_inhabitant_id INTEGER,
                    family_name TEXT NOT NULL,
                    monthly_income REAL NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'transferred', 'dissolved')),
                    notes TEXT DEFAULT '',
                    created_at TEXT NOT NULL DEFAULT (datetime('now')),
                    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                    FOREIGN KEY (household_id) REFERENCES households(id) ON DELETE SET NULL
                );

                CREATE TABLE IF NOT EXISTS inhabitants (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    rbi_id TEXT NOT NULL UNIQUE,
                    last_name TEXT NOT NULL,
                    first_name TEXT NOT NULL,
                    middle_name TEXT DEFAULT '',
                    suffix TEXT DEFAULT '',
                    birthdate TEXT NOT NULL,
                    place_of_birth TEXT DEFAULT '',
                    sex TEXT NOT NULL CHECK (sex IN ('Male', 'Female')),
                    civil_status TEXT NOT NULL DEFAULT 'Single',
                    citizenship TEXT NOT NULL DEFAULT 'Filipino',
                    religion TEXT DEFAULT '',
                    occupation TEXT DEFAULT '',
                    educational_attainment TEXT DEFAULT '',
                    contact_number TEXT DEFAULT '',
                    email TEXT DEFAULT '',
                    philhealth_no TEXT DEFAULT '',
                    voter_status TEXT NOT NULL DEFAULT 'Unregistered',
                    is_pwd INTEGER NOT NULL DEFAULT 0,
                    is_senior INTEGER NOT NULL DEFAULT 0,
                    is_solo_parent INTEGER NOT NULL DEFAULT 0,
                    is_4ps INTEGER NOT NULL DEFAULT 0,
                    is_ofw INTEGER NOT NULL DEFAULT 0,
                    household_id INTEGER,
                    family_id INTEGER,
                    relationship_to_head TEXT DEFAULT 'Member',
                    relationship_category TEXT NOT NULL DEFAULT 'Nuclear',
                    residency_status TEXT NOT NULL DEFAULT 'Active'
                        CHECK (residency_status IN ('Active', 'Transferred Out', 'Unassigned', 'Deceased')),
                    mother_maiden_name TEXT DEFAULT '',
                    father_name TEXT DEFAULT '',
                    notes TEXT DEFAULT '',
                    philsys_no TEXT DEFAULT '',
                    resident_type TEXT DEFAULT 'Permanent',
                    gender TEXT DEFAULT '',
                    blood_type TEXT DEFAULT '',
                    height_m TEXT DEFAULT '',
                    weight_kg TEXT DEFAULT '',
                    complexion TEXT DEFAULT '',
                    resident_voter TEXT DEFAULT 'No',
                    last_voted_year TEXT DEFAULT '',
                    ethnicity TEXT DEFAULT '',
                    education_status TEXT DEFAULT '',
                    employment_status TEXT DEFAULT '',
                    telephone_number TEXT DEFAULT '',
                    is_osc INTEGER NOT NULL DEFAULT 0,
                    is_osy INTEGER NOT NULL DEFAULT 0,
                    is_ip INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL DEFAULT (datetime('now')),
                    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                    FOREIGN KEY (household_id) REFERENCES households(id) ON DELETE SET NULL,
                    FOREIGN KEY (family_id) REFERENCES families(id) ON DELETE SET NULL
                );

                CREATE TABLE IF NOT EXISTS transfers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    transfer_type TEXT NOT NULL CHECK (transfer_type IN ('resident', 'family', 'household')),
                    subject_id INTEGER NOT NULL,
                    subject_name TEXT NOT NULL,
                    from_purok_id INTEGER,
                    from_household_id INTEGER,
                    from_family_id INTEGER,
                    to_purok_id INTEGER,
                    to_household_id INTEGER,
                    to_family_id INTEGER,
                    destination_external TEXT DEFAULT '',
                    reason TEXT NOT NULL,
                    transfer_date TEXT NOT NULL,
                    recorded_by INTEGER,
                    created_at TEXT NOT NULL DEFAULT (datetime('now')),
                    FOREIGN KEY (recorded_by) REFERENCES users(id) ON DELETE SET NULL
                );

                CREATE TABLE IF NOT EXISTS assistance_programs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    category TEXT NOT NULL,
                    sponsor TEXT NOT NULL DEFAULT 'Barangay LGU',
                    budget REAL NOT NULL DEFAULT 0,
                    start_date TEXT NOT NULL,
                    end_date TEXT DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'Active',
                    description TEXT DEFAULT '',
                    created_at TEXT NOT NULL DEFAULT (datetime('now'))
                );

                CREATE TABLE IF NOT EXISTS assistance_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    program_id INTEGER NOT NULL,
                    inhabitant_id INTEGER,
                    family_id INTEGER,
                    household_id INTEGER,
                    assistance_type TEXT NOT NULL,
                    relief_category TEXT NOT NULL DEFAULT 'Regular Program'
                        CHECK (relief_category IN ('Regular Program', 'Calamity-Related Relief')),
                    beneficiary_scope TEXT NOT NULL DEFAULT 'Household'
                        CHECK (beneficiary_scope IN ('Household', 'Family', 'Resident')),
                    amount_or_value TEXT NOT NULL,
                    date_given TEXT NOT NULL,
                    remarks TEXT DEFAULT '',
                    recorded_by INTEGER,
                    created_at TEXT NOT NULL DEFAULT (datetime('now')),
                    FOREIGN KEY (program_id) REFERENCES assistance_programs(id) ON DELETE CASCADE,
                    FOREIGN KEY (inhabitant_id) REFERENCES inhabitants(id) ON DELETE SET NULL,
                    FOREIGN KEY (family_id) REFERENCES families(id) ON DELETE SET NULL,
                    FOREIGN KEY (household_id) REFERENCES households(id) ON DELETE SET NULL
                );

                CREATE TABLE IF NOT EXISTS vaccination_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    inhabitant_id INTEGER NOT NULL,
                    vaccine_name TEXT NOT NULL,
                    dose_number TEXT NOT NULL,
                    date_administered TEXT NOT NULL,
                    next_due_date TEXT DEFAULT '',
                    administered_by TEXT DEFAULT '',
                    facility TEXT DEFAULT 'Barangay Health Station',
                    lot_number TEXT DEFAULT '',
                    adverse_reaction TEXT DEFAULT 'None',
                    remarks TEXT DEFAULT '',
                    recorded_by INTEGER,
                    created_at TEXT NOT NULL DEFAULT (datetime('now')),
                    FOREIGN KEY (inhabitant_id) REFERENCES inhabitants(id) ON DELETE RESTRICT
                );

                CREATE TABLE IF NOT EXISTS death_registry (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    inhabitant_id INTEGER,
                    is_resident INTEGER NOT NULL DEFAULT 1,
                    deceased_type TEXT DEFAULT 'Physical',
                    deceased_name TEXT NOT NULL,
                    sex TEXT NOT NULL CHECK (sex IN ('Male', 'Female')),
                    birthdate TEXT DEFAULT '',
                    date_of_death TEXT NOT NULL,
                    age_at_death INTEGER DEFAULT 0,
                    place_of_death TEXT NOT NULL,
                    cause_of_death TEXT NOT NULL,
                    informant_name TEXT NOT NULL,
                    informant_relation TEXT DEFAULT '',
                    burial_permit_no TEXT DEFAULT '',
                    remarks TEXT DEFAULT '',
                    recorded_by INTEGER,
                    created_at TEXT NOT NULL DEFAULT (datetime('now')),
                    FOREIGN KEY (inhabitant_id) REFERENCES inhabitants(id) ON DELETE RESTRICT
                );

                CREATE TABLE IF NOT EXISTS barangay_profile (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    barangay_name TEXT NOT NULL,
                    municipality_city TEXT NOT NULL,
                    province TEXT NOT NULL,
                    region TEXT NOT NULL,
                    zip_code TEXT DEFAULT '',
                    contact_number TEXT DEFAULT '',
                    email TEXT DEFAULT '',
                    address TEXT DEFAULT '',
                    captain_name TEXT DEFAULT '',
                    secretary_name TEXT DEFAULT '',
                    treasurer_name TEXT DEFAULT '',
                    seal_tagline TEXT DEFAULT 'Serving with Integrity & Excellence',
                    about_summary TEXT DEFAULT '',
                    mission TEXT DEFAULT '',
                    vision TEXT DEFAULT '',
                    core_values TEXT DEFAULT '',
                    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
                );

                CREATE TABLE IF NOT EXISTS barangay_officials (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    full_name TEXT NOT NULL,
                    position TEXT NOT NULL,
                    committee TEXT DEFAULT '',
                    term_start TEXT NOT NULL,
                    term_end TEXT NOT NULL,
                    contact_number TEXT DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'Active',
                    created_at TEXT NOT NULL DEFAULT (datetime('now'))
                );

                CREATE TABLE IF NOT EXISTS barangay_documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    category TEXT NOT NULL,
                    reference_number TEXT NOT NULL,
                    issued_date TEXT NOT NULL,
                    description TEXT DEFAULT '',
                    file_name TEXT DEFAULT '',
                    created_by INTEGER,
                    created_at TEXT NOT NULL DEFAULT (datetime('now'))
                );

                CREATE TABLE IF NOT EXISTS audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    username TEXT NOT NULL,
                    action TEXT NOT NULL,
                    module TEXT NOT NULL,
                    target_id TEXT DEFAULT '',
                    details TEXT DEFAULT '',
                    created_at TEXT NOT NULL DEFAULT (datetime('now'))
                );

                CREATE INDEX IF NOT EXISTS idx_inhabitants_name ON inhabitants(last_name, first_name);
                CREATE INDEX IF NOT EXISTS idx_inhabitants_household ON inhabitants(household_id);
                CREATE INDEX IF NOT EXISTS idx_inhabitants_family ON inhabitants(family_id);
                CREATE INDEX IF NOT EXISTS idx_inhabitants_status ON inhabitants(residency_status);
                CREATE INDEX IF NOT EXISTS idx_households_purok ON households(purok_id);
                CREATE INDEX IF NOT EXISTS idx_families_household ON families(household_id);
                CREATE INDEX IF NOT EXISTS idx_assistance_program ON assistance_records(program_id);
                CREATE INDEX IF NOT EXISTS idx_vaccination_inhabitant ON vaccination_records(inhabitant_id);
                CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_logs(created_at DESC);
                """
            )
            self._apply_migrations(conn)
            self._seed_initial_data(conn)

    def _apply_migrations(self, conn: sqlite3.Connection) -> None:
        def ensure_cols(table: str, specs: list[tuple[str, str]]) -> None:
            existing = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
            for col, col_def in specs:
                if col not in existing:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_def}")

        ensure_cols(
            "barangay_profile",
            [
                ("seal_tagline", "TEXT DEFAULT 'Serving with Integrity & Excellence'"),
                ("about_summary", "TEXT DEFAULT ''"),
                ("mission", "TEXT DEFAULT ''"),
                ("vision", "TEXT DEFAULT ''"),
                ("core_values", "TEXT DEFAULT ''"),
            ],
        )
        ensure_cols(
            "assistance_records",
            [
                ("relief_category", "TEXT NOT NULL DEFAULT 'Regular Program'"),
                ("beneficiary_scope", "TEXT NOT NULL DEFAULT ''"),
            ],
        )
        conn.execute(
            """
            UPDATE assistance_records
            SET beneficiary_scope = CASE
                WHEN inhabitant_id IS NOT NULL THEN 'Resident'
                WHEN family_id IS NOT NULL THEN 'Family'
                ELSE 'Household'
            END
            WHERE beneficiary_scope IS NULL
               OR TRIM(beneficiary_scope) = ''
               OR beneficiary_scope NOT IN ('Household', 'Family', 'Resident')
            """
        )
        ensure_cols(
            "inhabitants",
            [
                ("email", "TEXT DEFAULT ''"),
                ("philhealth_no", "TEXT DEFAULT ''"),
                ("mother_maiden_name", "TEXT DEFAULT ''"),
                ("father_name", "TEXT DEFAULT ''"),
                ("philsys_no", "TEXT DEFAULT ''"),
                ("resident_type", "TEXT DEFAULT 'Permanent'"),
                ("gender", "TEXT DEFAULT ''"),
                ("blood_type", "TEXT DEFAULT ''"),
                ("height_m", "TEXT DEFAULT ''"),
                ("weight_kg", "TEXT DEFAULT ''"),
                ("complexion", "TEXT DEFAULT ''"),
                ("resident_voter", "TEXT DEFAULT 'No'"),
                ("last_voted_year", "TEXT DEFAULT ''"),
                ("ethnicity", "TEXT DEFAULT ''"),
                ("education_status", "TEXT DEFAULT ''"),
                ("employment_status", "TEXT DEFAULT ''"),
                ("telephone_number", "TEXT DEFAULT ''"),
                ("is_osc", "INTEGER NOT NULL DEFAULT 0"),
                ("is_osy", "INTEGER NOT NULL DEFAULT 0"),
                ("is_ip", "INTEGER NOT NULL DEFAULT 0"),
                ("relationship_category", "TEXT NOT NULL DEFAULT 'Nuclear'"),
            ],
        )
        ensure_cols(
            "households",
            [
                ("household_name", "TEXT DEFAULT ''"),
                ("household_type", "TEXT DEFAULT 'Nuclear / Single Family'"),
                ("household_unit", "TEXT DEFAULT 'Single House'"),
                ("monthly_income", "REAL NOT NULL DEFAULT 0"),
                ("head_inhabitant_id", "INTEGER"),
            ],
        )
        ensure_cols("death_registry", [("deceased_type", "TEXT DEFAULT 'Physical'")])
        ensure_cols("barangay_documents", [("created_by", "INTEGER"), ("created_at", "TEXT DEFAULT (datetime('now'))")])
        ensure_cols("barangay_officials", [("created_at", "TEXT DEFAULT (datetime('now'))")])
        ensure_cols("users", [("recovery_code_hash", "TEXT DEFAULT ''")])

        conn.execute(
            """
            UPDATE inhabitants
            SET
                household_id = COALESCE(
                    household_id,
                    (SELECT f.household_id FROM families f WHERE f.head_inhabitant_id = inhabitants.id AND f.household_id IS NOT NULL ORDER BY f.family_code ASC, f.id ASC LIMIT 1)
                ),
                residency_status = 'Active'
            WHERE residency_status = 'Unassigned'
              AND (
                household_id IS NOT NULL
                OR id IN (SELECT head_inhabitant_id FROM families WHERE head_inhabitant_id IS NOT NULL AND household_id IS NOT NULL)
              )
            """
        )
        conn.execute(
            """
            UPDATE households
            SET head_inhabitant_id = (
                SELECT f.head_inhabitant_id
                FROM families f
                WHERE f.household_id = households.id AND f.head_inhabitant_id IS NOT NULL
                ORDER BY f.family_code ASC, f.id ASC
                LIMIT 1
            )
            WHERE head_inhabitant_id IS NULL
              AND EXISTS (
                SELECT 1 FROM families f WHERE f.household_id = households.id AND f.head_inhabitant_id IS NOT NULL
              )
            """
        )
        conn.execute(
            """
            DELETE FROM puroks
            WHERE LOWER(TRIM(name)) = 'purok durian'
              AND id NOT IN (SELECT DISTINCT purok_id FROM households WHERE purok_id IS NOT NULL)
            """
        )

    def _seed_initial_data(self, conn: sqlite3.Connection) -> None:
        profile_exists = conn.execute("SELECT COUNT(*) FROM barangay_profile").fetchone()[0]
        if profile_exists > 0:
            return

        d = BARANGAY_BAYAN_DEFAULTS
        conn.execute(
            """
            INSERT INTO barangay_profile (
                id, barangay_name, municipality_city, province, region, zip_code,
                contact_number, email, address, captain_name, secretary_name, treasurer_name,
                seal_tagline, about_summary, mission, vision, core_values
            ) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                d["barangay_name"],
                d["municipality_city"],
                d["province"],
                d["region"],
                d["zip_code"],
                d["contact_number"],
                d["email"],
                d["address"],
                d["captain_name"],
                d["secretary_name"],
                d["treasurer_name"],
                d["seal_tagline"],
                d["about_summary"],
                d["mission"],
                d["vision"],
                d["core_values"],
            ),
        )

        officials = [
            ("FELIMON C. CUYNO, JR.", "Punong Barangay", "Executive & Peace and Order", "2023-11-30", "2026-11-30", "", "Active"),
            ("GABRELITA S. COMILING", "Barangay Secretary", "Civil Registry & RBI Records", "2023-11-30", "2026-11-30", "", "Active"),
        ]
        conn.executemany(
            """
            INSERT INTO barangay_officials (full_name, position, committee, term_start, term_end, contact_number, status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            officials,
        )

        conn.execute(
            "INSERT INTO audit_logs (user_id, username, action, module, target_id, details) VALUES (NULL, 'system', 'INIT', 'System', 'rbi.db', 'Initialized clean SQLite3 RBI database for Barangay Bayan')"
        )

    def get_barangay_profile(self) -> dict[str, str]:
        with self.transaction() as conn:
            row = conn.execute("SELECT * FROM barangay_profile WHERE id = 1").fetchone()
            return dict(row) if row else {}

    def update_barangay_profile(self, data: dict[str, str]) -> dict[str, str]:
        current = self.get_barangay_profile()
        merged = {**current, **{k: str(v).strip() for k, v in data.items() if v is not None}}
        with self.transaction() as conn:
            conn.execute(
                """
                UPDATE barangay_profile SET
                    barangay_name = ?, municipality_city = ?, province = ?, region = ?,
                    zip_code = ?, contact_number = ?, email = ?, address = ?,
                    captain_name = ?, secretary_name = ?, treasurer_name = ?,
                    seal_tagline = ?, about_summary = ?, mission = ?, vision = ?, core_values = ?,
                    updated_at = datetime('now')
                WHERE id = 1
                """,
                (
                    merged.get("barangay_name", "Barangay Bayan"),
                    merged.get("municipality_city", "Municipality of Marihatag"),
                    merged.get("province", "Province of Surigao del Sur"),
                    merged.get("region", "Region XIII (Caraga)"),
                    merged.get("zip_code", "8306"),
                    merged.get("contact_number", ""),
                    merged.get("email", ""),
                    merged.get("address", ""),
                    merged.get("captain_name", "FELIMON C. CUYNO, JR."),
                    merged.get("secretary_name", "GABRELITA S. COMILING"),
                    merged.get("treasurer_name", ""),
                    merged.get("seal_tagline", BARANGAY_BAYAN_DEFAULTS["seal_tagline"]),
                    merged.get("about_summary", BARANGAY_BAYAN_DEFAULTS["about_summary"]),
                    merged.get("mission", BARANGAY_BAYAN_DEFAULTS["mission"]),
                    merged.get("vision", BARANGAY_BAYAN_DEFAULTS["vision"]),
                    merged.get("core_values", BARANGAY_BAYAN_DEFAULTS["core_values"]),
                ),
            )
            return dict(conn.execute("SELECT * FROM barangay_profile WHERE id = 1").fetchone())

    def log_audit(
        self,
        user_id: int | None,
        username: str,
        action: str,
        module: str,
        target_id: str | int = "",
        details: str = "",
        conn: sqlite3.Connection | None = None,
    ) -> None:
        sql = """
            INSERT INTO audit_logs (user_id, username, action, module, target_id, details)
            VALUES (?, ?, ?, ?, ?, ?)
        """
        params = (user_id, username, action, module, str(target_id), details)
        if conn is not None:
            conn.execute(sql, params)
        else:
            with self.transaction() as c:
                c.execute(sql, params)

    def create_backup(self, label: str = "manual") -> Path:
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        clean_label = "".join(ch for ch in label.lower() if ch.isalnum() or ch in ("_", "-"))[:24] or "manual"
        dest = self.backups_dir / f"rbi_backup_{stamp}_{clean_label}.db"
        src_conn = self.connect()
        dst_conn = sqlite3.connect(str(dest))
        try:
            src_conn.backup(dst_conn)
        finally:
            dst_conn.close()
            src_conn.close()
        return dest

    def validate_backup(self, candidate: str | Path) -> tuple[bool, str]:
        path = Path(candidate).resolve()
        if not path.exists() or path.stat().st_size < 100:
            return False, "Backup file does not exist or is empty."
        with open(path, "rb") as fh:
            if fh.read(16) != b"SQLite format 3\x00":
                return False, "File is not a valid SQLite 3 database."
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            tables = {
                row[0]
                for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            }
            missing = REQUIRED_TABLES - tables
            if missing:
                return False, f"Missing required tables: {', '.join(sorted(missing))}"
            return True, "Valid RBI SQLite3 backup."
        finally:
            conn.close()

    def restore_backup(self, source_file: str | Path) -> Path:
        src = Path(source_file).resolve()
        valid, msg = self.validate_backup(src)
        if not valid:
            raise ValueError(msg)
        safety = self.create_backup("pre_restore")
        shutil.copy2(src, self.db_path)
        for suffix in ("-wal", "-shm"):
            sidecar = Path(f"{self.db_path}{suffix}")
            if sidecar.exists():
                os.remove(sidecar)
        return safety
