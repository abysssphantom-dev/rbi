from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from database.db_manager import DatabaseManager
from services.auth_service import AuthService, PermissionErrorRBI
from services.community_service import CommunityService
from services.registry_service import RegistryService

class TestRBICore(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test_rbi.db"
        self.db = DatabaseManager(self.db_path)
        self.auth = AuthService(self.db)
        self.registry = RegistryService(self.db)
        self.community = CommunityService(self.db)

        self.admin = self.auth.claim_initial_admin("admin", "Barangay Admin", "StrongPass123!")
        self.staff = self.auth.create_user(self.admin, "staff1", "Barangay Staff", "StaffPass123!", "staff")
        self.health = self.auth.create_user(self.admin, "nurse1", "Barangay Nurse", "HealthPass123!", "health_officer")
        with self.db.transaction() as conn:
            conn.execute("INSERT INTO puroks (name, leader_name, description) VALUES (?, ?, ?)", ("Purok 1", "", "Test Zone 1"))
            conn.execute("INSERT INTO puroks (name, leader_name, description) VALUES (?, ?, ?)", ("Purok Lanzones", "", "Test Zone 2"))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_auth_and_rbac_boundaries(self) -> None:
        self.assertIsNotNone(self.auth.authenticate("admin", "StrongPass123!"))
        self.assertIsNone(self.auth.authenticate("admin", "WrongPassword"))
        with self.assertRaises(PermissionErrorRBI):
            self.auth.list_users(self.staff)

    def test_multi_family_household_and_profile_preserving_transfer(self) -> None:
        puroks = self.registry.list_puroks()
        hh1 = self.registry.create_household(self.staff, puroks[0]["id"], "12 Sampaguita St.")
        hh2 = self.registry.create_household(self.staff, puroks[1]["id"], "44 Narra Ave.")

        fam1 = self.registry.create_family(self.staff, "Santos Primary", hh1["id"], 25000)
        fam2 = self.registry.create_family(self.staff, "Santos-Diaz Extended", hh1["id"], 18000)

        res = self.registry.register_inhabitant(
            self.staff,
            {
                "last_name": "Diaz",
                "first_name": "Mark",
                "birthdate": "1991-02-18",
                "sex": "Male",
                "household_id": hh1["id"],
                "family_id": fam2["id"],
                "relationship_to_head": "Head",
            },
        )

        households = self.registry.list_households(purok_id=puroks[0]["id"])
        self.assertEqual(households[0]["family_count"], 2)

        self.registry.record_transfer(
            self.staff, "resident", res["id"], "Relocated to Narra", "2026-09-01", is_external=False, to_household_id=hh2["id"]
        )
        updated = self.registry.search_inhabitants(query=res["rbi_id"])[0]
        self.assertEqual(updated["household_id"], hh2["id"])
        self.assertEqual(updated["residency_status"], "Active")

        self.registry.record_transfer(
            self.staff, "resident", res["id"], "Job transfer", "2026-10-01", is_external=True, destination_external="Calamba, Laguna"
        )
        archived = self.registry.search_inhabitants(query=res["rbi_id"])[0]
        self.assertEqual(archived["residency_status"], "Transferred Out")
        self.assertIsNone(archived["household_id"])

    def test_restricted_health_and_death_preserves_profile(self) -> None:
        puroks = self.registry.list_puroks()
        hh = self.registry.create_household(self.admin, puroks[0]["id"], "88 Molave Rd.")
        res = self.registry.register_inhabitant(
            self.admin,
            {"last_name": "Garcia", "first_name": "Rodolfo", "birthdate": "1956-08-08", "sex": "Male", "household_id": hh["id"]},
        )

        with self.assertRaises(PermissionErrorRBI):
            self.community.list_vaccinations(self.staff)
        with self.assertRaises(PermissionErrorRBI):
            self.community.record_vaccination(self.staff, res["id"], "Flu", "Annual", "2026-05-01")

        self.community.record_vaccination(self.health, res["id"], "Influenza", "Annual 2026", "2026-05-01")
        vax_rows = self.community.list_vaccinations(self.health)
        self.assertEqual(len(vax_rows), 1)

        self.community.record_death(
            self.staff, True, "2026-10-12", "Santa Rosa Hospital", "Natural Causes", "Teresita Garcia", inhabitant_id=res["id"]
        )
        profile = self.registry.search_inhabitants(query=res["rbi_id"])[0]
        self.assertEqual(profile["residency_status"], "Deceased")

    def test_csv_import_export_form_c_and_backup_restore(self) -> None:
        csv_data = "last_name,first_name,birthdate,sex\nReyes,Ana,1994-03-11,Female\nCruz,Lito,1988-07-22,Male\n"
        summary = self.community.import_inhabitants_csv(self.staff, csv_data)
        self.assertEqual(summary["imported"], 2)
        self.assertEqual(len(summary["errors"]), 0)

        exported = self.community.export_inhabitants_csv()
        self.assertIn("Reyes", exported)

        form_c = self.community.generate_form_c_html()
        self.assertIn("RBI FORM C", form_c)

        backup_file = self.db.create_backup("before_change")
        self.registry.register_inhabitant(
            self.admin, {"last_name": "Temp", "first_name": "User", "birthdate": "2000-01-01", "sex": "Male"}
        )
        self.assertEqual(len(self.registry.search_inhabitants()), 3)

        self.db.restore_backup(backup_file)
        self.assertEqual(len(self.registry.search_inhabitants()), 2)

    def test_proposal_hash_table_and_save_record_algorithm(self) -> None:
        from services.hash_index import RBIHashIndexService

        puroks = self.registry.list_puroks()
        self.registry.create_household(self.admin, puroks[1]["id"], "Purok 2 Sample Residence", household_number="HH-018")
        self.registry.create_household(self.admin, puroks[0]["id"], "Purok 1 Other House", household_number="HH-019")

        index = RBIHashIndexService(self.db)
        self.assertIsNotNone(index.lookup_household("HH-018"))
        self.assertIsNone(index.lookup_household("HH-999"))

        msg = index.save_record(
            self.admin,
            action="ADD",
            household_id="HH-018",
            resident_id="R-104",
            details={
                "first_name": "Sample",
                "last_name": "Member",
                "birthdate": "1995-04-10",
                "sex": "Female",
            },
            vaccine={
                "vaccine_name": "Sample vaccine",
                "dose_number": "Dose 1",
                "date_administered": "2026-10-12",
            },
            assistance_entries=[
                {
                    "assistance_type": "Regular Food Pack",
                    "relief_category": "Regular Program",
                    "amount_or_value": "PHP 1,500",
                    "date_given": "2026-10-15",
                },
                {
                    "assistance_type": "Typhoon Relief Kit",
                    "relief_category": "Calamity-Related Relief",
                    "amount_or_value": "PHP 2,000",
                    "date_given": "2026-10-18",
                },
            ],
        )
        self.assertEqual(msg, "Record saved")

        self.assertTrue(index.is_duplicate_resident_id("R-104"))
        res_entry = index.lookup_resident("R-104")
        self.assertIsNotNone(res_entry)
        self.assertEqual(res_entry["household_id"], "HH-018")
        self.assertEqual(len(res_entry["vaccination_history"]), 1)

        hh_entry = index.lookup_household("HH-018")
        self.assertIn("R-104", hh_entry["members"])
        self.assertEqual(len(hh_entry["assistance_history"]), 2)
        categories = {a["relief_category"] for a in hh_entry["assistance_history"]}
        self.assertEqual(categories, {"Regular Program", "Calamity-Related Relief"})

        dup_msg = index.save_record(
            self.admin,
            action="ADD",
            household_id="HH-018",
            resident_id="R-104",
            details={"first_name": "Dup", "last_name": "User", "birthdate": "1990-01-01", "sex": "Male"},
        )
        self.assertEqual(dup_msg, "Duplicate resident ID")

        missing_hh = index.save_record(
            self.admin,
            action="ADD",
            household_id="HH-404",
            resident_id="R-105",
            details={"first_name": "New", "last_name": "User", "birthdate": "1990-01-01", "sex": "Male"},
        )
        self.assertEqual(missing_hh, "Household not found")

        mismatch = index.save_record(
            self.admin,
            action="UPDATE",
            household_id="HH-019",
            resident_id="R-104",
            details={"occupation": "Teacher"},
        )
        self.assertEqual(mismatch, "Household ID mismatch")

        upd = index.save_record(
            self.admin,
            action="UPDATE",
            household_id="HH-018",
            resident_id="R-104",
            details={"occupation": "Nurse"},
        )
        self.assertEqual(upd, "Record saved")
        self.assertEqual(index.lookup_resident("R-104")["details"]["occupation"], "Nurse")
        self.assertEqual(index.lookup_resident("R-104")["details"]["first_name"], "Sample")

        admin_summary = index.get_household_summary(self.admin, "HH-018")
        self.assertEqual(len(admin_summary["members"]), 1)
        self.assertEqual(len(admin_summary["vaccination_entries"]), 1)
        self.assertEqual(len(admin_summary["assistance_history"]), 2)

        staff_summary = index.get_household_summary(self.staff, "HH-018")
        self.assertIsNone(staff_summary["vaccination_entries"])
        self.assertEqual(len(staff_summary["assistance_history"]), 2)

        self.assertEqual(len(index.search_residents_by_name("Sample")), 1)

    def test_barangay_bayan_profile_relationships_and_form_a(self) -> None:
        profile = self.db.get_barangay_profile()
        self.assertEqual(profile["barangay_name"], "Barangay Bayan")
        self.assertEqual(profile["zip_code"], "8306")
        self.assertEqual(profile["captain_name"], "FELIMON C. CUYNO, JR.")
        self.assertEqual(profile["secretary_name"], "GABRELITA S. COMILING")

        puroks = self.registry.list_puroks()
        hh = self.registry.create_household(self.admin, puroks[0]["id"], "Purok Durian, Bayan", household_number="HH-01-001")
        r1 = self.registry.register_inhabitant(
            self.admin,
            {
                "last_name": "Comiling",
                "first_name": "Renalina",
                "birthdate": "2002-06-15",
                "sex": "Female",
                "household_id": hh["id"],
                "relationship_to_head": "Head",
            },
        )
        r2 = self.registry.register_inhabitant(
            self.admin,
            {
                "last_name": "Cabalde",
                "first_name": "Jander",
                "birthdate": "2001-03-20",
                "sex": "Male",
                "household_id": hh["id"],
                "relationship_to_head": "Boarder",
            },
        )
        self.assertEqual(r1["relationship_category"], "Nuclear")
        self.assertEqual(r2["relationship_category"], "Non-Relative")

        form_a = self.community.generate_form_a_html("HH-01-001")
        self.assertIn("Barangay Bayan", form_a)
        self.assertIn("FELIMON C. CUYNO, JR.", form_a)
        self.assertIn("GABRELITA S. COMILING", form_a)
        self.assertIn("Non-Relative", form_a)

class TestPythonServerParity(unittest.TestCase):

    def setUp(self) -> None:
        import threading
        from python_server import create_server

        self.tmp = tempfile.TemporaryDirectory()
        self.web_dir = Path(self.tmp.name) / "web"
        self.web_dir.mkdir(parents=True, exist_ok=True)
        (self.web_dir / "index.html").write_text("<!doctype html><html><body>RBI Barangay Bayan</body></html>", encoding="utf-8")

        self.db_path = Path(self.tmp.name) / "live_parity.db"
        self.httpd, self.ctx = create_server(
            host="127.0.0.1",
            port=0,
            db_path=self.db_path,
            seed_demo=False,
            web_dir=self.web_dir,
        )
        self.port = self.httpd.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmp.cleanup()

    def _req(self, method: str, path: str, body: dict | None = None, token: str | None = None) -> tuple[int, dict | str]:
        import json
        import urllib.error
        import urllib.request

        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Accept": "application/json"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(f"{self.base_url}{path}", data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read().decode("utf-8")
                ct = resp.headers.get("Content-Type", "")
                return resp.status, (json.loads(raw) if "application/json" in ct else raw)
        except urllib.error.HTTPError as err:
            raw = err.read().decode("utf-8")
            try:
                return err.code, json.loads(raw)
            except Exception:
                return err.code, raw

    def test_python_server_api_parity(self) -> None:
        status, html = self._req("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("Records of Barangay Inhabitants (RBI) — Barangay Bayan", html)

        status, auth_status = self._req("GET", "/api/auth/status")
        self.assertEqual(status, 200)
        self.assertTrue(auth_status["needsSetup"])
        self.assertEqual(auth_status["barangay"]["barangay_name"], "Barangay Bayan")

        status, boot = self._req(
            "POST",
            "/api/auth/bootstrap",
            {"username": "admin", "full_name": "Barangay Secretary", "password": "Password123!"},
        )
        self.assertEqual(status, 201)
        admin_token = boot["token"]
        self.assertTrue(admin_token)

        status, dash = self._req("GET", "/api/dashboard", token=admin_token)
        self.assertEqual(status, 200)
        self.assertEqual(dash["totals"]["activePopulation"], 0)
        self.assertEqual(len(dash["purokBreakdown"]), 0)
        self.assertEqual(len(dash["activeDemographics"]), 0)

        status, brgy = self._req("GET", "/api/barangay", token=admin_token)
        self.assertEqual(status, 200)
        self.assertEqual(brgy["profile"]["zip_code"], "8306")
        self.assertEqual(brgy["profile"]["captain_name"], "FELIMON C. CUYNO, JR.")
        self.assertEqual(brgy["profile"]["secretary_name"], "GABRELITA S. COMILING")
        self.assertEqual(len(brgy["officials"]), 2)

        status, purok_created = self._req(
            "POST",
            "/api/puroks",
            {"name": "Purok Casting", "leader_name": "", "description": "Zone 1"},
            token=admin_token,
        )
        self.assertEqual(status, 201)
        purok_id = purok_created["id"]

        status, hh_created = self._req(
            "POST",
            "/api/households",
            {"household_number": "HH-01-001", "purok_id": purok_id, "address": "Purok Casting, Bayan"},
            token=admin_token,
        )
        self.assertEqual(status, 201)
        hh_id = hh_created["id"]

        status, saved = self._req(
            "POST",
            "/api/records/save",
            {
                "action": "ADD",
                "household_id": "HH-01-001",
                "resident_id": "RBI-2026-0001",
                "details": {
                    "first_name": "Elena",
                    "last_name": "Tester",
                    "birthdate": "1998-05-14",
                    "sex": "Female",
                    "relationship_to_head": "Head",
                },
                "vaccine": {
                    "vaccine_name": "COVID-19 Pfizer-BioNTech",
                    "dose_number": "1st Dose",
                    "date_administered": "2026-05-14",
                },
                "assistance_entries": [
                    {
                        "assistance_type": "Food Pack",
                        "relief_category": "Regular Program",
                        "amount_or_value": "PHP 1,500",
                        "date_given": "2026-06-01",
                    }
                ],
            },
            token=admin_token,
        )
        self.assertEqual(status, 200)
        self.assertEqual(saved["message"], "Record saved")

        status, chk = self._req("GET", "/api/inhabitants/check-id?rbi_id=RBI-2026-0001", token=admin_token)
        self.assertEqual(status, 200)
        self.assertTrue(chk["exists"])
        self.assertIn("O(1)", chk["lookupMode"])

        status, srch = self._req("GET", "/api/search?q=HH-01-001", token=admin_token)
        self.assertEqual(status, 200)
        self.assertIn("O(1)", srch["lookupMode"])
        self.assertEqual(len(srch["households"]), 1)

        status, hh = self._req("GET", f"/api/households/{hh_id}", token=admin_token)
        self.assertEqual(status, 200)
        self.assertEqual(hh["household"]["household_number"], "HH-01-001")
        self.assertEqual(len(hh["members"]), 1)
        self.assertIn("assistance", hh)
        self.assertIn("vaccinations", hh)

        for ep in (
            f"/api/reports/form-a/{hh_id}",
            "/api/reports/form-b/1",
            "/api/reports/form-c",
            "/api/reports/official-lists",
        ):
            st, data = self._req("GET", ep, token=admin_token)
            self.assertEqual(st, 200, f"Endpoint {ep} failed: {data}")
            self.assertEqual(data["profile"]["barangay_name"], "Barangay Bayan")

        st, lists_admin = self._req("GET", "/api/reports/official-lists", token=admin_token)
        self.assertEqual(st, 200)
        self.assertTrue(lists_admin["canViewVaccinations"])
        self.assertEqual(len(lists_admin["assistanceBeneficiaries"]), 1)
        self.assertGreaterEqual(len(lists_admin["assistancePrograms"]), 1)
        self.assertEqual(len(lists_admin["vaccinatedResidents"]), 1)

        st, covid_lists = self._req("GET", "/api/reports/official-lists?vaccine=COVID-19", token=admin_token)
        self.assertEqual(st, 200)
        self.assertEqual(len(covid_lists["vaccinatedResidents"]), 1)
        self.assertTrue(all("covid" in row["vaccine_name"].lower() for row in covid_lists["vaccinatedResidents"]))

        status, _ = self._req(
            "POST",
            "/api/users",
            {"username": "staff_demo", "full_name": "Staff User", "password": "Password123!", "role": "staff"},
            token=admin_token,
        )
        self.assertEqual(status, 201)
        status, staff_login = self._req("POST", "/api/auth/login", {"username": "staff_demo", "password": "Password123!"})
        self.assertEqual(status, 200)
        status, vax_denied = self._req("GET", "/api/vaccinations", token=staff_login["token"])
        self.assertEqual(status, 403)
        status, lists_staff = self._req("GET", "/api/reports/official-lists", token=staff_login["token"])
        self.assertEqual(status, 200)
        self.assertFalse(lists_staff["canViewVaccinations"])
        self.assertIsNone(lists_staff["vaccinatedResidents"])
        self.assertEqual(len(lists_staff["assistanceBeneficiaries"]), 1)

        status, bk = self._req("POST", "/api/backups", {"label": "parity"}, token=admin_token)
        self.assertEqual(status, 201)
        self.assertTrue(bk["filename"].endswith(".db"))

        status, reg = self._req(
            "POST",
            "/api/auth/register",
            {
                "username": "newstaff",
                "full_name": "New Barangay Staff",
                "password": "InitialPass123!",
                "role": "admin",
            },
        )
        self.assertEqual(status, 201)
        self.assertEqual(reg["user"]["role"], "staff")

        status, bad_reset = self._req(
            "POST",
            "/api/auth/forgot-password",
            {
                "username": "newstaff",
                "admin_password": "WrongAdminPassword!",
                "new_password": "ResetPass456!",
            },
        )
        self.assertEqual(status, 400)

        status, ok_reset = self._req(
            "POST",
            "/api/auth/forgot-password",
            {
                "username": "newstaff",
                "admin_password": "Password123!",
                "new_password": "ResetPass456!",
            },
        )
        self.assertEqual(status, 200)

        status, login_after = self._req(
            "POST",
            "/api/auth/login",
            {"username": "newstaff", "password": "ResetPass456!"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(login_after["user"]["username"], "newstaff")

        import io
        import json
        import urllib.request
        import zipfile

        with urllib.request.urlopen(f"{self.base_url}/", timeout=10) as resp:
            html_body = resp.read().decode("utf-8")
            self.assertEqual(resp.status, 200)
            self.assertIn("RBI.views.dashboard", html_body)
            self.assertIn("Forgot password?", html_body)
            self.assertIn("Back to Sign Up", html_body)
            self.assertIn("pw-eye-btn", html_body)
            self.assertNotIn("Security Recovery Code", html_body)

        with urllib.request.urlopen(f"{self.base_url}/assets/barangay_seal.jpg", timeout=10) as resp:
            seal_bytes = resp.read()
            self.assertEqual(resp.status, 200)
            self.assertTrue(seal_bytes.startswith(b"\xff\xd8"))

        excel_req = urllib.request.Request(
            f"{self.base_url}/api/reports/excel",
            data=json.dumps({
                "filename": "test_families.xlsx",
                "sheet_name": "Families",
                "title": "Barangay Bayan — Families",
                "headers": ["No.", "Name"],
                "rows": [[1, "Dela Cruz, Juan"]],
            }).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {admin_token}"},
            method="POST",
        )
        with urllib.request.urlopen(excel_req, timeout=10) as resp:
            xlsx_bytes = resp.read()
            self.assertEqual(resp.status, 200)
            with zipfile.ZipFile(io.BytesIO(xlsx_bytes), "r") as zf:
                self.assertIn("xl/worksheets/sheet1.xml", zf.namelist())

        zip_req = urllib.request.Request(
            f"{self.base_url}/api/desktop-package/download",
            headers={"Authorization": f"Bearer {admin_token}"},
            method="GET",
        )
        with urllib.request.urlopen(zip_req, timeout=10) as resp:
            zip_bytes = resp.read()
            self.assertEqual(resp.status, 200)
            with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
                names = zf.namelist()
                self.assertTrue(len(names) >= 25)
                for n in names:
                    self.assertTrue(n.endswith(".py"), f"Non-.py file found in export: {n}")
                self.assertIn("rbi/main.py", names)
                self.assertIn("rbi/python_server.py", names)
                self.assertIn("rbi/ui/dashboard_view.py", names)
                self.assertIn("rbi/ui/auth_view.py", names)
                self.assertIn("rbi/services/excel_service.py", names)

if __name__ == "__main__":
    unittest.main()
