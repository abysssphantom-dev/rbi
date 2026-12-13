from __future__ import annotations

import datetime
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any
import webbrowser

from database.db_manager import DatabaseManager
from services.auth_service import AuthService
from services.community_service import CommunityService
from services.hash_index import RBIHashIndexService
from services.registry_service import RegistryService

def launch_tkinter_app(db_path: str = "data/rbi.db") -> None:
    db = DatabaseManager(db_path)
    auth = AuthService(db)
    registry = RegistryService(db)
    community = CommunityService(db)
    hash_index = RBIHashIndexService(db)
    session: dict[str, Any] = {"user": None}

    root = tk.Tk()
    root.title("Records of Barangay Inhabitants (RBI) — Barangay Bayan")
    root.geometry("1160x740")
    root.configure(bg="#EEF6F5")

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure("TFrame", background="#EEF6F5")
    style.configure("Card.TFrame", background="#FFFFFF", relief="solid", borderwidth=1)
    style.configure("Header.TLabel", background="#0F766E", foreground="#FFFFFF", font=("Segoe UI", 13, "bold"))
    style.configure("Title.TLabel", background="#EEF6F5", foreground="#0D2626", font=("Segoe UI", 13, "bold"))
    style.configure("Accent.TButton", background="#0F766E", foreground="#FFFFFF", font=("Segoe UI", 10, "bold"))

    container = ttk.Frame(root)
    container.pack(fill="both", expand=True)

    def clear() -> None:
        for child in container.winfo_children():
            child.destroy()

    def render_workspace() -> None:
        clear()
        profile = db.get_barangay_profile()
        user = session["user"]
        header = tk.Frame(container, bg="#0F766E", padx=16, pady=10)
        header.pack(fill="x")
        tk.Label(
            header,
            text=f"{profile.get('barangay_name', 'Barangay Bayan')} — RBI Desktop (Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro})",
            bg="#0F766E",
            fg="#FFFFFF",
            font=("Segoe UI", 13, "bold"),
        ).pack(side="left")
        tk.Label(
            header,
            text=f"Signed in: {user['full_name']} ({user['role']})",
            bg="#0F766E",
            fg="#CCFBF1",
            font=("Segoe UI", 10),
        ).pack(side="right")

        nb = ttk.Notebook(container)
        nb.pack(fill="both", expand=True, padx=14, pady=12)

        tab_dash = ttk.Frame(nb, padding=14)
        nb.add(tab_dash, text="Dashboard & O(1) Lookup")

        kpi_var = tk.StringVar()

        def refresh_kpis() -> None:
            hash_index.sync()
            s = registry.dashboard_summary()
            hs = hash_index.stats()
            kpi_var.set(
                f"Active Population: {s['active_population']}   |   Households: {s['households']}   |   "
                f"Families: {s['families']}   |   Hash Index Keys: {hs['households_indexed']} HH / {hs['residents_indexed']} Residents"
            )

        refresh_kpis()
        ttk.Label(tab_dash, textvariable=kpi_var, style="Title.TLabel").pack(anchor="w", pady=(0, 12))

        lookup_row = ttk.Frame(tab_dash)
        lookup_row.pack(fill="x", pady=6)
        lookup_entry = ttk.Entry(lookup_row, width=42)
        lookup_entry.pack(side="left", padx=(0, 8))
        lookup_out = tk.Text(tab_dash, height=12, font=("Consolas", 10), bg="#FFFFFF", fg="#0D2626")

        def do_lookup() -> None:
            hash_index.sync()
            key = lookup_entry.get().strip()
            lookup_out.delete("1.0", "end")
            if not key:
                lookup_out.insert("end", "Enter a Household Code (e.g. HH-01-001) or Resident ID (e.g. R-104).\n")
                return
            summary = hash_index.get_household_summary(session["user"], key)
            if summary:
                hh = summary["household"]
                lookup_out.insert("end", f"[O(1) HOUSEHOLD SUMMARY] {hh['household_number']} — {hh['purok_name']} ({hh['address']})\n")
                lookup_out.insert("end", f"1. Members ({len(summary['members'])}):\n")
                for m in summary["members"]:
                    lookup_out.insert("end", f"   - {m['rbi_id']} | {m['first_name']} {m['last_name']} ({m.get('relationship_to_head', 'Member')})\n")
                lookup_out.insert("end", f"2. Assistance History ({len(summary['assistance_history'])}):\n")
                for a in summary["assistance_history"]:
                    lookup_out.insert("end", f"   - {a['date_given']}: {a['assistance_type']} [{a.get('relief_category', 'Regular Program')}] ({a['amount_or_value']})\n")
                vax = summary["vaccination_entries"]
                if vax is None:
                    lookup_out.insert("end", "3. Vaccination Entries: [RESTRICTED — Admin / Health Officer RBAC required]\n")
                else:
                    lookup_out.insert("end", f"3. Vaccination Entries ({len(vax)}):\n")
                    for v in vax:
                        lookup_out.insert("end", f"   - {v['date_administered']}: {v['resident_id']} — {v['vaccine_name']} ({v['dose_number']})\n")
                return
            res = hash_index.lookup_resident(key)
            if res:
                d = res["details"]
                lookup_out.insert("end", f"[O(1) RESIDENT HIT] {res['resident_id']} — {d['first_name']} {d['last_name']} ({d['sex']}, Age {d['age']})\n")
                lookup_out.insert("end", f"Household: {res['household_id'] or 'Unassigned'} | Status: {d['residency_status']}\n")
                return
            matches = hash_index.search_residents_by_name(key)
            if matches:
                lookup_out.insert("end", f"[O(n) NAME SCAN] Found {len(matches)} resident(s):\n")
                for m in matches:
                    d = m["details"]
                    lookup_out.insert("end", f"   - {m['resident_id']} | {d['first_name']} {d['last_name']} (HH: {m['household_id'] or 'Unassigned'})\n")
            else:
                lookup_out.insert("end", f"No matching household or resident found for '{key}'.\n")

        ttk.Button(lookup_row, text="O(1) Lookup / 3-Part Summary", command=do_lookup).pack(side="left")
        lookup_out.pack(fill="both", expand=True, pady=8)

        tab_hh = ttk.Frame(nb, padding=14)
        nb.add(tab_hh, text="Households")
        puroks = registry.list_puroks()
        hh_form = ttk.Frame(tab_hh)
        hh_form.pack(fill="x", pady=(0, 8))
        purok_var = tk.StringVar(value=puroks[0]["name"] if puroks else "")
        purok_map = {p["name"]: p["id"] for p in puroks}
        ttk.Label(hh_form, text="Purok:").pack(side="left")
        ttk.Combobox(hh_form, textvariable=purok_var, values=list(purok_map.keys()), width=22, state="readonly").pack(side="left", padx=4)
        ttk.Label(hh_form, text="Code (opt):").pack(side="left")
        hh_code_e = ttk.Entry(hh_form, width=14)
        hh_code_e.pack(side="left", padx=4)
        ttk.Label(hh_form, text="Address:").pack(side="left")
        hh_addr_e = ttk.Entry(hh_form, width=28)
        hh_addr_e.pack(side="left", padx=4)

        hh_tree = ttk.Treeview(tab_hh, columns=("code", "purok", "address", "members"), show="headings")
        for col, lbl in [("code", "Household No."), ("purok", "Purok"), ("address", "Address"), ("members", "Members")]:
            hh_tree.heading(col, text=lbl)
        hh_tree.pack(fill="both", expand=True)

        def refresh_hh() -> None:
            hh_tree.delete(*hh_tree.get_children())
            for h in registry.list_households():
                hh_tree.insert("", "end", values=(h["household_number"], h["purok_name"], h["address"], h["member_count"]))
            refresh_kpis()

        def add_hh() -> None:
            try:
                res = registry.create_household(
                    session["user"],
                    purok_map.get(purok_var.get(), 1),
                    hh_addr_e.get(),
                    household_number=hh_code_e.get(),
                )
                hh_code_e.delete(0, "end")
                hh_addr_e.delete(0, "end")
                refresh_hh()
                messagebox.showinfo("Household Created", f"Saved {res['household_number']}")
            except Exception as exc:
                messagebox.showerror("Error", str(exc))

        ttk.Button(hh_form, text="Add Household", command=add_hh).pack(side="left", padx=6)
        refresh_hh()

        tab_res = ttk.Frame(nb, padding=14)
        nb.add(tab_res, text="Inhabitants & SAVE_RECORD")
        r_form = ttk.Frame(tab_res)
        r_form.pack(fill="x", pady=(0, 8))
        ttk.Label(r_form, text="HH Code:").grid(row=0, column=0, sticky="w")
        sr_hh = ttk.Entry(r_form, width=14)
        sr_hh.grid(row=0, column=1, padx=4, pady=2)
        ttk.Label(r_form, text="Resident ID:").grid(row=0, column=2, sticky="w")
        sr_rid = ttk.Entry(r_form, width=16)
        sr_rid.grid(row=0, column=3, padx=4, pady=2)
        ttk.Label(r_form, text="First Name:").grid(row=0, column=4, sticky="w")
        sr_fn = ttk.Entry(r_form, width=16)
        sr_fn.grid(row=0, column=5, padx=4, pady=2)
        ttk.Label(r_form, text="Last Name:").grid(row=0, column=6, sticky="w")
        sr_ln = ttk.Entry(r_form, width=16)
        sr_ln.grid(row=0, column=7, padx=4, pady=2)

        ttk.Label(r_form, text="Birthdate:").grid(row=1, column=0, sticky="w")
        sr_dob = ttk.Entry(r_form, width=14)
        sr_dob.insert(0, "1995-04-10")
        sr_dob.grid(row=1, column=1, padx=4, pady=2)
        ttk.Label(r_form, text="Sex:").grid(row=1, column=2, sticky="w")
        sr_sex = ttk.Combobox(r_form, values=["Male", "Female"], width=13, state="readonly")
        sr_sex.set("Female")
        sr_sex.grid(row=1, column=3, padx=4, pady=2)
        ttk.Label(r_form, text="Vaccine (opt):").grid(row=1, column=4, sticky="w")
        sr_vax = ttk.Entry(r_form, width=16)
        sr_vax.grid(row=1, column=5, padx=4, pady=2)
        ttk.Label(r_form, text="Relief (opt):").grid(row=1, column=6, sticky="w")
        sr_aid = ttk.Entry(r_form, width=16)
        sr_aid.grid(row=1, column=7, padx=4, pady=2)

        res_tree = ttk.Treeview(tab_res, columns=("id", "name", "sex", "rel", "hh", "status"), show="headings")
        for col, lbl in [("id", "RBI ID"), ("name", "Full Name"), ("sex", "Sex"), ("rel", "Relationship"), ("hh", "Household"), ("status", "Status")]:
            res_tree.heading(col, text=lbl)
        res_tree.pack(fill="both", expand=True)

        def refresh_res() -> None:
            res_tree.delete(*res_tree.get_children())
            for r in registry.search_inhabitants():
                res_tree.insert(
                    "",
                    "end",
                    values=(
                        r["rbi_id"],
                        f"{r['last_name']}, {r['first_name']}",
                        r["sex"],
                        f"{r.get('relationship_to_head', 'Member')}",
                        r.get("household_number") or "Unassigned",
                        r["residency_status"],
                    ),
                )
            refresh_kpis()

        def run_sr() -> None:
            hash_index.sync()
            vax = {"vaccine_name": sr_vax.get().strip(), "dose_number": "Dose 1", "date_administered": datetime.date.today().isoformat()} if sr_vax.get().strip() else None
            aid = [{"assistance_type": sr_aid.get().strip(), "relief_category": "Regular Program", "amount_or_value": "Standard Relief", "date_given": datetime.date.today().isoformat()}] if sr_aid.get().strip() else None
            msg = hash_index.save_record(
                session["user"],
                action="ADD",
                household_id=sr_hh.get(),
                resident_id=sr_rid.get(),
                details={"first_name": sr_fn.get(), "last_name": sr_ln.get(), "birthdate": sr_dob.get(), "sex": sr_sex.get()},
                vaccine=vax,
                assistance_entries=aid,
            )
            if msg == "Record saved":
                refresh_res()
                refresh_hh()
                messagebox.showinfo("SAVE_RECORD", msg)
            else:
                messagebox.showwarning("SAVE_RECORD", msg)

        ttk.Button(r_form, text="Run SAVE_RECORD (ADD)", command=run_sr).grid(row=2, column=0, columnspan=2, pady=8, sticky="w")
        refresh_res()

        tab_rep = ttk.Frame(nb, padding=14)
        nb.add(tab_rep, text="Reports & Backup")

        def open_form_c() -> None:
            out = Path("data/rbi_form_c.html").resolve()
            out.write_text(community.generate_form_c_html(), encoding="utf-8")
            webbrowser.open(out.as_uri())
            messagebox.showinfo("RBI Form C", f"Opened {out}")

        def do_csv() -> None:
            out = Path(f"data/rbi_inhabitants_{datetime.date.today().isoformat()}.csv").resolve()
            out.write_text(community.export_inhabitants_csv(), encoding="utf-8")
            messagebox.showinfo("CSV Export", f"Exported to {out}")

        def do_backup() -> None:
            try:
                auth.require_role(session["user"], "admin")
                dest = db.create_backup("desktop")
                messagebox.showinfo("SQLite3 Backup", f"Saved backup: {dest.name}")
            except Exception as exc:
                messagebox.showerror("Backup Denied", str(exc))

        ttk.Button(tab_rep, text="Generate Printable RBI Form C", command=open_form_c).pack(anchor="w", pady=6)
        ttk.Button(tab_rep, text="Export Inhabitants CSV", command=do_csv).pack(anchor="w", pady=6)
        ttk.Button(tab_rep, text="Create SQLite3 Backup", command=do_backup).pack(anchor="w", pady=6)

    def render_auth() -> None:
        clear()
        needs_setup = auth.needs_first_run_setup()
        card = ttk.Frame(container, padding=28, style="Card.TFrame")
        card.place(relx=0.5, rely=0.5, anchor="center")

        ttk.Label(card, text="Records of Barangay Inhabitants (RBI)", font=("Segoe UI", 15, "bold"), background="#FFFFFF", foreground="#0D2626").pack(pady=(0, 4))
        ttk.Label(
            card,
            text="Barangay Bayan, Marihatag, Surigao del Sur · First-Run Setup" if needs_setup else "Barangay Bayan · Sign In",
            background="#FFFFFF",
            foreground="#475569",
        ).pack(pady=(0, 14))

        ttk.Label(card, text="Username", background="#FFFFFF").pack(anchor="w")
        u_in = ttk.Entry(card, width=34)
        if needs_setup:
            u_in.insert(0, "admin")
        u_in.pack(pady=(2, 8))

        n_in = ttk.Entry(card, width=34)
        if needs_setup:
            ttk.Label(card, text="Full Name", background="#FFFFFF").pack(anchor="w")
            n_in.insert(0, "Barangay Administrator")
            n_in.pack(pady=(2, 8))

        ttk.Label(card, text="Password", background="#FFFFFF").pack(anchor="w")
        p_in = ttk.Entry(card, width=34, show="*")
        p_in.pack(pady=(2, 14))

        def submit() -> None:
            try:
                if needs_setup:
                    session["user"] = auth.claim_initial_admin(u_in.get(), n_in.get(), p_in.get())
                else:
                    user = auth.authenticate(u_in.get(), p_in.get())
                    if not user:
                        messagebox.showerror("Login Failed", "Invalid username or password.")
                        return
                    session["user"] = user
                render_workspace()
            except Exception as exc:
                messagebox.showerror("Authentication Error", str(exc))

        ttk.Button(card, text="Create Admin & Enter" if needs_setup else "Sign In", command=submit).pack(fill="x")

    render_auth()
    root.mainloop()
