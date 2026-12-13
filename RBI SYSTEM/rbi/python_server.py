from __future__ import annotations

import base64
import csv
import datetime
import io
import json
import mimetypes
import os
import re
import shutil
import socket
import tempfile
import time
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from database.db_manager import DatabaseManager
from services.auth_service import AuthService
from services.excel_service import build_xlsx_bytes
from services.hash_index import RBIHashIndexService
from services.registry_service import compute_age, infer_relationship_category
from services.token_service import TokenService
from ui.app_renderer import render_app_html
from ui.assets_data import get_barangay_seal_bytes

PROJECT_ROOT = Path(__file__).resolve().parent
WEB_DIR = PROJECT_ROOT / "web"

AGE_BRACKET_DEFS: list[tuple[str, int, int | None]] = [
    ("Under 5 years old", 0, 4),
    ("5-9 years old", 5, 9),
    ("10-14 years old", 10, 14),
    ("15-19 years old", 15, 19),
    ("20-24 years old", 20, 24),
    ("25-29 years old", 25, 29),
    ("30-34 years old", 30, 34),
    ("35-39 years old", 35, 39),
    ("40-44 years old", 40, 44),
    ("45-49 years old", 45, 49),
    ("50-54 years old", 50, 54),
    ("55-59 years old", 55, 59),
    ("60-64 years old", 60, 64),
    ("65-69 years old", 65, 69),
    ("70-74 years old", 70, 74),
    ("75-79 years old", 75, 79),
    ("80 years old and over", 80, None),
]

class RBIAppContext:

    def __init__(self, db_path: str | Path = "data/rbi.db", seed_demo: bool = False, web_dir: Path | None = None) -> None:
        self.db = DatabaseManager(db_path, seed_demo=seed_demo)
        self.auth = AuthService(self.db)
        self.tokens = TokenService(self.db.db_path.parent)
        self.hash_index = RBIHashIndexService(self.db)
        self.web_dir = (web_dir or WEB_DIR).resolve()
        self.reset_attempts: dict[str, tuple[int, float]] = {}

    def next_rbi_id(self, conn: Any) -> str:
        year = datetime.date.today().year
        seq = conn.execute("SELECT COUNT(*) FROM inhabitants").fetchone()[0] + 1
        while True:
            cand = f"RBI-{year}-{seq:04d}"
            if not conn.execute("SELECT 1 FROM inhabitants WHERE rbi_id = ?", (cand,)).fetchone():
                return cand
            seq += 1

def _csv_cell(val: Any) -> str:
    s = "" if val is None else str(val)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        s = "'" + s
    if any(c in s for c in ('"', ",", "\n", "\r")):
        return '"' + s.replace('"', '""') + '"'
    return s

def _to_csv(rows: list[dict[str, Any]], headers: list[str]) -> str:
    lines = [",".join(headers)]
    for r in rows:
        lines.append(",".join(_csv_cell(r.get(h)) for h in headers))
    return "\r\n".join(lines)

def _format_complete_name(r: dict[str, Any]) -> str:
    first_part = " ".join(x for x in (r.get("first_name", ""), r.get("suffix", "")) if x).strip()
    middle_part = f" {r['middle_name']}" if r.get("middle_name") else ""
    return f"{r.get('last_name', '')}, {first_part}{middle_part}".strip().upper()

def _classify_members(members: list[dict[str, Any]]) -> str:
    if not members:
        return "Unclassified"
    if len(members) == 1:
        return "One-Person"
    has_ext = False
    has_nr = False
    for m in members:
        cat = str(m.get("relationship_category") or "").strip()
        rel = str(m.get("relationship_to_head") or "").strip().lower()
        if cat == "Extended" or rel in {
            "father", "mother", "parent", "sibling", "grandson", "granddaughter", "grandchild", "in-law", "relative"
        }:
            has_ext = True
        if cat == "Non-Relative" or rel in {"househelper", "boarder", "non-relative", "tenant"}:
            has_nr = True
    if has_ext and has_nr:
        return "Extended + Non-Relative"
    if has_ext:
        return "Extended"
    if has_nr:
        return "Nuclear + Non-Relative"
    return "Nuclear"

def _int_param(q: dict[str, list[str]], name: str, default: int = 0) -> int:
    try:
        return int(q.get(name, [str(default)])[0])
    except (ValueError, IndexError):
        return default

def _str_param(q: dict[str, list[str]], name: str, default: str = "") -> str:
    vals = q.get(name)
    return vals[0].strip() if vals else default

def make_handler(ctx: RBIAppContext) -> type[BaseHTTPRequestHandler]:
    class RBIRequestHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def _send_json(self, status: int, data: Any) -> None:
            raw = json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _send_bytes(self, status: int, content_type: str, payload: bytes, filename: str | None = None) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            if filename:
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.end_headers()
            self.wfile.write(payload)

        def _read_body_bytes(self) -> bytes:
            length = int(self.headers.get("Content-Length", "0") or 0)
            if length <= 0:
                return b""
            return self.rfile.read(length)

        def _read_json(self) -> dict[str, Any]:
            raw = self._read_body_bytes()
            if not raw:
                return {}
            try:
                parsed = json.loads(raw.decode("utf-8"))
                return parsed if isinstance(parsed, dict) else {}
            except Exception:
                return {}

        def _require_auth(self) -> dict[str, Any] | None:
            auth_hdr = self.headers.get("Authorization", "")
            token = auth_hdr[7:].strip() if auth_hdr.startswith("Bearer ") else ""
            user = ctx.tokens.verify(token)
            if not user:
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Authentication required. Please sign in."})
                return None
            return user

        def _require_role(self, user: dict[str, Any], *roles: str) -> bool:
            if user.get("role") not in roles:
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "Access denied for your account role."})
                return False
            return True

        def do_OPTIONS(self) -> None:
            self.send_response(HTTPStatus.NO_CONTENT)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            query = urllib.parse.parse_qs(parsed.query)
            if path.startswith("/api/"):
                self._dispatch_api("GET", path, query)
            else:
                self._serve_static(path)

        def do_POST(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            self._dispatch_api("POST", parsed.path, urllib.parse.parse_qs(parsed.query))

        def do_PUT(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            self._dispatch_api("PUT", parsed.path, urllib.parse.parse_qs(parsed.query))

        def do_DELETE(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            self._dispatch_api("DELETE", parsed.path, urllib.parse.parse_qs(parsed.query))

        def _serve_static(self, req_path: str) -> None:
            clean = urllib.parse.unquote(req_path.split("?", 1)[0])
            if clean in ("/assets/barangay_seal.jpg", "/assets/barangay_seal.png"):
                self._send_bytes(HTTPStatus.OK, "image/jpeg", get_barangay_seal_bytes())
                return
            html = render_app_html(hot_reload=True)
            data = html.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _dispatch_api(self, method: str, path: str, query: dict[str, list[str]]) -> None:
            try:
                if method == "GET" and path == "/api/auth/status":
                    with ctx.db.transaction() as conn:
                        cnt = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
                        prof = conn.execute("SELECT barangay_name, municipality_city, province FROM barangay_profile WHERE id = 1").fetchone()
                    self._send_json(200, {
                        "needsSetup": cnt == 0,
                        "envPasscodeActive": False,
                        "barangay": dict(prof) if prof else {
                            "barangay_name": "Barangay Bayan",
                            "municipality_city": "Municipality of Marihatag",
                            "province": "Province of Surigao del Sur",
                        },
                    })
                    return

                if method == "POST" and path == "/api/auth/bootstrap":
                    b = self._read_json()
                    username = str(b.get("username", "")).strip()
                    full_name = str(b.get("full_name", "")).strip()
                    password = str(b.get("password", ""))
                    if len(username) < 3 or not re.match(r"^[a-zA-Z0-9._-]+$", username):
                        self._send_json(400, {"error": "Username must be at least 3 characters (letters, numbers, ., _, -)."})
                        return
                    try:
                        created = ctx.auth.claim_initial_admin(username, full_name, password)
                    except ValueError as exc:
                        msg = str(exc)
                        self._send_json(409 if "already exists" in msg.lower() else 400, {"error": msg})
                        return
                    self._send_json(201, {"token": ctx.tokens.sign(created), "user": created})
                    return

                if method == "POST" and path == "/api/auth/register":
                    b = self._read_json()
                    username = str(b.get("username", "")).strip()
                    full_name = str(b.get("full_name", "")).strip()
                    password = str(b.get("password", ""))
                    if len(username) < 3 or not re.match(r"^[a-zA-Z0-9._-]+$", username):
                        self._send_json(400, {"error": "Username must be at least 3 characters (letters, numbers, ., _, -)."})
                        return
                    try:
                        created = ctx.auth.register_staff(username, full_name, password)
                    except ValueError as exc:
                        msg = str(exc)
                        self._send_json(409 if "taken" in msg.lower() else 400, {"error": msg})
                        return
                    self._send_json(201, {"token": ctx.tokens.sign(created), "user": created})
                    return

                if method == "POST" and path == "/api/auth/forgot-password":
                    b = self._read_json()
                    username = str(b.get("username", "")).strip()
                    admin_password = str(b.get("admin_password", ""))
                    new_password = str(b.get("new_password", ""))
                    now_ts = time.time()
                    client_ip = self.client_address[0] if self.client_address else "local"
                    rate_key = f"{client_ip}:{username.lower()}"
                    attempts, win_start = ctx.reset_attempts.get(rate_key, (0, now_ts))
                    if now_ts - win_start <= 900 and attempts >= 5:
                        self._send_json(429, {"error": "Too many failed reset attempts. Please wait 15 minutes and try again."})
                        return
                    try:
                        ctx.auth.reset_password_with_admin(username, admin_password, new_password)
                    except ValueError as exc:
                        if now_ts - win_start > 900:
                            ctx.reset_attempts[rate_key] = (1, now_ts)
                        else:
                            ctx.reset_attempts[rate_key] = (attempts + 1, win_start)
                        msg = str(exc)
                        if "invalid username or administrator password" in msg.lower():
                            msg = "Invalid username or administrator password. Ask your Barangay Administrator for assistance."
                        self._send_json(400, {"error": msg})
                        return
                    ctx.reset_attempts.pop(rate_key, None)
                    self._send_json(200, {"message": "Password reset successfully. You can now sign in with your new password."})
                    return

                if method == "POST" and path == "/api/auth/login":
                    b = self._read_json()
                    username = str(b.get("username", "")).strip()
                    password = str(b.get("password", ""))
                    if not username or not password:
                        self._send_json(400, {"error": "Username and password are required."})
                        return
                    user = ctx.auth.authenticate(username, password)
                    if not user:
                        self._send_json(401, {"error": "Invalid username or password."})
                        return
                    self._send_json(200, {"token": ctx.tokens.sign(user), "user": user})
                    return

                user = self._require_auth()
                if not user:
                    return

                if method == "GET" and path == "/api/auth/me":
                    self._send_json(200, {"user": user})
                    return

                if method == "GET" and path == "/api/auth/me/profile":
                    with ctx.db.transaction() as conn:
                        row = conn.execute(
                            "SELECT id, username, full_name, role, status, recovery_code_hash, created_at, updated_at FROM users WHERE id = ?",
                            (user["id"],),
                        ).fetchone()
                        has_recovery = bool(row["recovery_code_hash"]) if row else False
                        acct = (
                            {
                                "id": row["id"],
                                "username": row["username"],
                                "full_name": row["full_name"],
                                "role": row["role"],
                                "status": row["status"],
                                "created_at": row["created_at"],
                                "updated_at": row["updated_at"],
                            }
                            if row
                            else {**user, "created_at": None, "updated_at": None}
                        )
                        total_actions = conn.execute(
                            "SELECT COUNT(*) FROM audit_logs WHERE lower(username) = lower(?)",
                            (acct["username"],),
                        ).fetchone()[0]
                        last_login = conn.execute(
                            "SELECT created_at FROM audit_logs WHERE lower(username) = lower(?) AND action = 'LOGIN' ORDER BY id DESC LIMIT 1",
                            (acct["username"],),
                        ).fetchone()
                        recent = [
                            dict(r)
                            for r in conn.execute(
                                "SELECT id, user_id, username, action, module, target_id, details, created_at FROM audit_logs WHERE lower(username) = lower(?) ORDER BY id DESC LIMIT 20",
                                (acct["username"],),
                            ).fetchall()
                        ]
                    self._send_json(200, {
                        "user": acct,
                        "hasRecoveryCode": has_recovery,
                        "stats": {"totalActions": total_actions, "lastLoginAt": last_login["created_at"] if last_login else None},
                        "recentActivity": recent,
                    })
                    return

                if method == "PUT" and path == "/api/auth/me":
                    b = self._read_json()
                    full_name = str(b.get("full_name", "")).strip()
                    if len(full_name) < 2:
                        self._send_json(400, {"error": "Full name must be at least 2 characters."})
                        return
                    new_pw = str(b.get("new_password") or "")
                    cur_pw = str(b.get("current_password") or "")
                    recovery_code = str(b.get("recovery_code") or "").strip()
                    with ctx.db.transaction() as conn:
                        row = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
                        if not row:
                            self._send_json(404, {"error": "User account not found."})
                            return
                        if new_pw or recovery_code:
                            if not cur_pw or not AuthService.verify_password(cur_pw, row["password_hash"]):
                                self._send_json(400, {"error": "Current password is incorrect."})
                                return
                        if new_pw and len(new_pw) < 8:
                            self._send_json(400, {"error": "New password must be at least 8 characters."})
                            return
                        if recovery_code and len(recovery_code) < 6:
                            self._send_json(400, {"error": "Security recovery code must be at least 6 characters."})
                            return
                        if new_pw and recovery_code:
                            conn.execute(
                                "UPDATE users SET full_name = ?, password_hash = ?, recovery_code_hash = ?, updated_at = datetime('now') WHERE id = ?",
                                (full_name, AuthService.hash_password(new_pw), AuthService.hash_password(recovery_code), row["id"]),
                            )
                        elif new_pw:
                            conn.execute(
                                "UPDATE users SET full_name = ?, password_hash = ?, updated_at = datetime('now') WHERE id = ?",
                                (full_name, AuthService.hash_password(new_pw), row["id"]),
                            )
                        elif recovery_code:
                            conn.execute(
                                "UPDATE users SET full_name = ?, recovery_code_hash = ?, updated_at = datetime('now') WHERE id = ?",
                                (full_name, AuthService.hash_password(recovery_code), row["id"]),
                            )
                        else:
                            conn.execute("UPDATE users SET full_name = ?, updated_at = datetime('now') WHERE id = ?", (full_name, row["id"]))
                        safe = {"id": row["id"], "username": row["username"], "full_name": full_name, "role": row["role"], "status": row["status"]}
                        ctx.db.log_audit(safe["id"], safe["username"], "UPDATE_PROFILE", "Authentication", safe["id"], "Updated profile", conn)
                    self._send_json(200, {"token": ctx.tokens.sign(safe), "user": safe})
                    return

                if method == "GET" and path == "/api/users":
                    if not self._require_role(user, "admin"):
                        return
                    self._send_json(200, {"users": ctx.auth.list_users(user)})
                    return

                if method == "POST" and path == "/api/users":
                    if not self._require_role(user, "admin"):
                        return
                    b = self._read_json()
                    try:
                        created = ctx.auth.create_user(
                            user,
                            str(b.get("username", "")),
                            str(b.get("full_name", "")),
                            str(b.get("password", "")),
                            str(b.get("role", "staff")),
                        )
                        self._send_json(201, {"user": created})
                    except Exception as exc:
                        msg = str(exc)
                        self._send_json(409 if "UNIQUE" in msg else 400, {"error": "Username already exists." if "UNIQUE" in msg else msg})
                    return

                m = re.match(r"^/api/users/(\d+)$", path)
                if method == "PUT" and m:
                    if not self._require_role(user, "admin"):
                        return
                    tid = int(m.group(1))
                    b = self._read_json()
                    with ctx.db.transaction() as conn:
                        existing = conn.execute("SELECT * FROM users WHERE id = ?", (tid,)).fetchone()
                        if not existing:
                            self._send_json(404, {"error": "User not found."})
                            return
                        next_role = b.get("role") if b.get("role") in ("admin", "staff", "health_officer") else existing["role"]
                        next_status = b.get("status") if b.get("status") in ("active", "inactive") else existing["status"]
                        if tid == user["id"] and next_status == "inactive":
                            self._send_json(400, {"error": "You cannot deactivate your own active administrator account."})
                            return
                        new_name = str(b.get("full_name")).strip() if b.get("full_name") else existing["full_name"]
                        pw = str(b.get("password") or "")
                        if pw:
                            if len(pw) < 8:
                                self._send_json(400, {"error": "New password must be at least 8 characters."})
                                return
                            conn.execute(
                                "UPDATE users SET full_name=?, role=?, status=?, password_hash=?, updated_at=datetime('now') WHERE id=?",
                                (new_name, next_role, next_status, AuthService.hash_password(pw), tid),
                            )
                        else:
                            conn.execute(
                                "UPDATE users SET full_name=?, role=?, status=?, updated_at=datetime('now') WHERE id=?",
                                (new_name, next_role, next_status, tid),
                            )
                        ctx.db.log_audit(user["id"], user["username"], "UPDATE_USER", "Users", tid, f"Updated {existing['username']} ({next_role}, {next_status})", conn)
                        updated = dict(conn.execute("SELECT id, username, full_name, role, status, created_at, updated_at FROM users WHERE id=?", (tid,)).fetchone())
                    self._send_json(200, {"user": updated})
                    return

                if method == "GET" and path == "/api/audit-logs":
                    if not self._require_role(user, "admin"):
                        return
                    limit = min(200, max(10, _int_param(query, "limit", 100)))
                    mod = _str_param(query, "module")
                    with ctx.db.transaction() as conn:
                        if mod:
                            rows = conn.execute("SELECT * FROM audit_logs WHERE module = ? ORDER BY id DESC LIMIT ?", (mod, limit)).fetchall()
                        else:
                            rows = conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
                    self._send_json(200, {"logs": [dict(r) for r in rows]})
                    return

                if method == "GET" and path == "/api/dashboard":
                    self._handle_dashboard()
                    return

                if method == "GET" and path == "/api/puroks":
                    with ctx.db.transaction() as conn:
                        rows = conn.execute(
                            """
                            SELECT p.*,
                                (SELECT COUNT(*) FROM households h WHERE h.purok_id = p.id AND h.status = 'active') AS household_count,
                                (SELECT COUNT(*) FROM inhabitants i JOIN households h2 ON i.household_id = h2.id WHERE h2.purok_id = p.id AND i.residency_status = 'Active') AS resident_count
                            FROM puroks p ORDER BY p.name COLLATE NOCASE ASC
                            """
                        ).fetchall()
                    self._send_json(200, {"puroks": [dict(r) for r in rows]})
                    return

                if method == "POST" and path == "/api/puroks":
                    if not self._require_role(user, "admin"):
                        return
                    b = self._read_json()
                    name = str(b.get("name", "")).strip()
                    if not name:
                        self._send_json(400, {"error": "Purok name is required."})
                        return
                    with ctx.db.transaction() as conn:
                        cur = conn.execute(
                            "INSERT INTO puroks (name, leader_name, description) VALUES (?, ?, ?)",
                            (name, str(b.get("leader_name", "")).strip(), str(b.get("description", "")).strip()),
                        )
                        pid = int(cur.lastrowid)
                        ctx.db.log_audit(user["id"], user["username"], "CREATE_PUROK", "Puroks", pid, f"Added {name}", conn)
                    self._send_json(201, {"id": pid})
                    return

                m_purok = re.match(r"^/api/puroks/(\d+)$", path)
                if method == "DELETE" and m_purok:
                    if not self._require_role(user, "admin"):
                        return
                    pid = int(m_purok.group(1))
                    with ctx.db.transaction() as conn:
                        existing = conn.execute("SELECT id, name FROM puroks WHERE id = ?", (pid,)).fetchone()
                        if not existing:
                            self._send_json(404, {"error": "Purok not found."})
                            return
                        hh_cnt = conn.execute("SELECT COUNT(*) FROM households WHERE purok_id = ?", (pid,)).fetchone()[0]
                        if hh_cnt > 0:
                            self._send_json(
                                409,
                                {
                                    "error": f'Cannot delete "{existing["name"]}" because {hh_cnt} household(s) are still assigned to it. Reassign those households to another Purok first.'
                                },
                            )
                            return
                        conn.execute("UPDATE transfers SET from_purok_id = NULL WHERE from_purok_id = ?", (pid,))
                        conn.execute("UPDATE transfers SET to_purok_id = NULL WHERE to_purok_id = ?", (pid,))
                        conn.execute("DELETE FROM puroks WHERE id = ?", (pid,))
                        ctx.db.log_audit(user["id"], user["username"], "DELETE_PUROK", "Puroks", pid, f"Deleted {existing['name']}", conn)
                    self._send_json(200, {"ok": True})
                    return

                if method == "GET" and path == "/api/barangay":
                    with ctx.db.transaction() as conn:
                        profile = dict(conn.execute("SELECT * FROM barangay_profile WHERE id = 1").fetchone())
                        officials = [dict(r) for r in conn.execute("SELECT * FROM barangay_officials ORDER BY status ASC, id ASC").fetchall()]
                        documents = [dict(r) for r in conn.execute("SELECT * FROM barangay_documents ORDER BY issued_date DESC, id DESC").fetchall()]
                    self._send_json(200, {"profile": profile, "officials": officials, "documents": documents})
                    return

                if method == "PUT" and path == "/api/barangay/profile":
                    if not self._require_role(user, "admin"):
                        return
                    b = self._read_json()
                    if not str(b.get("barangay_name", "")).strip() or not str(b.get("municipality_city", "")).strip():
                        self._send_json(400, {"error": "Barangay name and municipality/city are required."})
                        return
                    updated = ctx.db.update_barangay_profile(b)
                    ctx.db.log_audit(user["id"], user["username"], "UPDATE_PROFILE", "Barangay Information", 1, f"Updated {updated['barangay_name']}")
                    self._send_json(200, {"profile": updated})
                    return

                if method == "POST" and path == "/api/barangay/officials":
                    if not self._require_role(user, "admin"):
                        return
                    b = self._read_json()
                    if not str(b.get("full_name", "")).strip() or not str(b.get("position", "")).strip():
                        self._send_json(400, {"error": "Official name and position are required."})
                        return
                    with ctx.db.transaction() as conn:
                        cur = conn.execute(
                            "INSERT INTO barangay_officials (full_name, position, committee, term_start, term_end, contact_number, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (
                                str(b["full_name"]).strip(),
                                str(b["position"]).strip(),
                                str(b.get("committee", "")).strip(),
                                str(b.get("term_start") or datetime.date.today().isoformat()),
                                str(b.get("term_end", "")),
                                str(b.get("contact_number", "")).strip(),
                                "Former" if b.get("status") == "Former" else "Active",
                            ),
                        )
                        oid = int(cur.lastrowid)
                        ctx.db.log_audit(user["id"], user["username"], "ADD_OFFICIAL", "Barangay Information", oid, f"Added {b['full_name']}", conn)
                        official = dict(conn.execute("SELECT * FROM barangay_officials WHERE id = ?", (oid,)).fetchone())
                    self._send_json(201, {"official": official})
                    return

                m = re.match(r"^/api/barangay/officials/(\d+)$", path)
                if m and method == "PUT":
                    if not self._require_role(user, "admin"):
                        return
                    oid = int(m.group(1))
                    b = self._read_json()
                    with ctx.db.transaction() as conn:
                        conn.execute(
                            "UPDATE barangay_officials SET full_name=?, position=?, committee=?, term_start=?, term_end=?, contact_number=?, status=? WHERE id=?",
                            (
                                str(b.get("full_name", "")).strip(),
                                str(b.get("position", "")).strip(),
                                str(b.get("committee", "")).strip(),
                                str(b.get("term_start", "")),
                                str(b.get("term_end", "")),
                                str(b.get("contact_number", "")).strip(),
                                "Former" if b.get("status") == "Former" else "Active",
                                oid,
                            ),
                        )
                        official = dict(conn.execute("SELECT * FROM barangay_officials WHERE id = ?", (oid,)).fetchone())
                    self._send_json(200, {"official": official})
                    return

                if m and method == "DELETE":
                    if not self._require_role(user, "admin"):
                        return
                    oid = int(m.group(1))
                    with ctx.db.transaction() as conn:
                        conn.execute("DELETE FROM barangay_officials WHERE id = ?", (oid,))
                    self._send_json(200, {"ok": True})
                    return

                if method == "POST" and path == "/api/barangay/documents":
                    if not self._require_role(user, "admin"):
                        return
                    b = self._read_json()
                    if not str(b.get("title", "")).strip() or not str(b.get("reference_number", "")).strip():
                        self._send_json(400, {"error": "Document title and reference number are required."})
                        return
                    with ctx.db.transaction() as conn:
                        cur = conn.execute(
                            "INSERT INTO barangay_documents (title, category, reference_number, issued_date, description, file_name, created_by) VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (
                                str(b["title"]).strip(),
                                str(b.get("category", "Resolution")).strip(),
                                str(b["reference_number"]).strip(),
                                str(b.get("issued_date") or datetime.date.today().isoformat()),
                                str(b.get("description", "")).strip(),
                                str(b.get("file_name", "")).strip(),
                                user["id"],
                            ),
                        )
                        did = int(cur.lastrowid)
                        doc = dict(conn.execute("SELECT * FROM barangay_documents WHERE id = ?", (did,)).fetchone())
                    self._send_json(201, {"document": doc})
                    return

                m = re.match(r"^/api/barangay/documents/(\d+)$", path)
                if m and method == "DELETE":
                    if not self._require_role(user, "admin"):
                        return
                    with ctx.db.transaction() as conn:
                        conn.execute("DELETE FROM barangay_documents WHERE id = ?", (int(m.group(1)),))
                    self._send_json(200, {"ok": True})
                    return

                if method == "GET" and path == "/api/inhabitants/check-id":
                    ctx.hash_index.sync()
                    rid = _str_param(query, "rbi_id")
                    existing = ctx.hash_index.lookup_resident(rid) if rid else None
                    self._send_json(200, {
                        "exists": bool(existing),
                        "lookupMode": "O(1) Hash Key Lookup",
                        "existingName": f"{existing['details']['first_name']} {existing['details']['last_name']}" if existing else None,
                        "existingHousehold": existing["household_id"] if existing else None,
                    })
                    return

                if method == "POST" and path == "/api/records/save":
                    if not self._require_role(user, "admin", "staff", "health_officer"):
                        return
                    b = self._read_json()
                    ctx.hash_index.sync()
                    msg = ctx.hash_index.save_record(
                        user,
                        action=str(b.get("action", "ADD")),
                        household_id=str(b.get("household_id", "")),
                        resident_id=str(b.get("resident_id", "")),
                        details=b.get("details") if isinstance(b.get("details"), dict) else {},
                        vaccine=b.get("vaccine") if isinstance(b.get("vaccine"), dict) else None,
                        assistance_entries=b.get("assistance_entries") if isinstance(b.get("assistance_entries"), list) else None,
                    )
                    ok = msg == "Record saved"
                    self._send_json(200 if ok else (409 if msg == "Duplicate resident ID" else 400), {"ok": ok, "message": msg})
                    return

                if method == "GET" and path == "/api/inhabitants":
                    self._handle_list_inhabitants(query)
                    return

                if method == "POST" and path == "/api/inhabitants":
                    if not self._require_role(user, "admin", "staff"):
                        return
                    self._handle_create_inhabitant(user)
                    return

                if method == "POST" and path == "/api/inhabitants/deduplicate":
                    if not self._require_role(user, "admin", "staff"):
                        return
                    self._handle_deduplicate_inhabitants(user)
                    return

                m = re.match(r"^/api/inhabitants/(\d+)$", path)
                if m and method == "GET":
                    self._handle_get_inhabitant(user, int(m.group(1)))
                    return
                if m and method == "PUT":
                    if not self._require_role(user, "admin", "staff"):
                        return
                    self._handle_update_inhabitant(user, int(m.group(1)))
                    return
                if m and method == "DELETE":
                    if not self._require_role(user, "admin", "staff"):
                        return
                    self._handle_delete_inhabitant(user, int(m.group(1)))
                    return

                if method == "GET" and path == "/api/households":
                    self._handle_list_households(query)
                    return
                if method == "POST" and path == "/api/households":
                    if not self._require_role(user, "admin", "staff"):
                        return
                    self._handle_create_household(user)
                    return
                m = re.match(r"^/api/households/(\d+)$", path)
                if m and method == "GET":
                    self._handle_get_household(user, int(m.group(1)))
                    return
                if m and method == "PUT":
                    if not self._require_role(user, "admin", "staff"):
                        return
                    self._handle_update_household(user, int(m.group(1)))
                    return

                if method == "GET" and path == "/api/families":
                    self._handle_list_families(query)
                    return
                if method == "POST" and path == "/api/families":
                    if not self._require_role(user, "admin", "staff"):
                        return
                    self._handle_create_family(user)
                    return
                m = re.match(r"^/api/families/(\d+)$", path)
                if m and method == "GET":
                    self._handle_get_family(int(m.group(1)))
                    return
                if m and method == "PUT":
                    if not self._require_role(user, "admin", "staff"):
                        return
                    self._handle_update_family(user, int(m.group(1)))
                    return
                m = re.match(r"^/api/families/(\d+)/members$", path)
                if m and method == "POST":
                    if not self._require_role(user, "admin", "staff"):
                        return
                    self._handle_assign_family_member(user, int(m.group(1)))
                    return
                m = re.match(r"^/api/families/(\d+)/members/(\d+)$", path)
                if m and method == "DELETE":
                    if not self._require_role(user, "admin", "staff"):
                        return
                    self._handle_unassign_family_member(user, int(m.group(1)), int(m.group(2)))
                    return

                if method == "GET" and path == "/api/transfers":
                    self._handle_list_transfers()
                    return
                if method == "POST" and path == "/api/transfers":
                    if not self._require_role(user, "admin", "staff"):
                        return
                    self._handle_create_transfer(user)
                    return
                if method == "GET" and path == "/api/search":
                    self._handle_global_search(query)
                    return

                if method == "GET" and path == "/api/assistance/programs":
                    with ctx.db.transaction() as conn:
                        rows = conn.execute(
                            """
                            SELECT ap.*, (SELECT COUNT(*) FROM assistance_records ar WHERE ar.program_id = ap.id) AS beneficiary_count
                            FROM assistance_programs ap ORDER BY ap.start_date DESC, ap.id DESC
                            """
                        ).fetchall()
                    self._send_json(200, {"programs": [dict(r) for r in rows]})
                    return

                if method == "POST" and path == "/api/assistance/programs":
                    if not self._require_role(user, "admin", "staff"):
                        return
                    b = self._read_json()
                    clean_title = str(b.get("title", "")).strip()
                    clean_category = str(b.get("category", "")).strip()
                    if not clean_title or not clean_category:
                        self._send_json(400, {"error": "Program title and category are required."})
                        return
                    with ctx.db.transaction() as conn:
                        dup = conn.execute(
                            "SELECT id FROM assistance_programs WHERE LOWER(TRIM(title)) = LOWER(TRIM(?))",
                            (clean_title,),
                        ).fetchone()
                        if dup:
                            self._send_json(409, {"error": f'An assistance program titled "{clean_title}" already exists.'})
                            return
                        cur = conn.execute(
                            "INSERT INTO assistance_programs (title, category, sponsor, budget, start_date, end_date, status, description) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                            (
                                clean_title,
                                clean_category,
                                str(b.get("sponsor", "Barangay LGU")).strip(),
                                float(b.get("budget") or 0),
                                str(b.get("start_date") or datetime.date.today().isoformat()),
                                str(b.get("end_date", "")),
                                b.get("status") if b.get("status") in ("Active", "Completed", "Planned") else "Active",
                                str(b.get("description", "")).strip(),
                            ),
                        )
                        pid = int(cur.lastrowid)
                        ctx.db.log_audit(user["id"], user["username"], "CREATE_PROGRAM", "Community Assistance", pid, clean_title, conn)
                    self._send_json(201, {"id": pid})
                    return

                m_prog = re.match(r"^/api/assistance/programs/(\d+)$", path)
                if m_prog and method == "DELETE":
                    if not self._require_role(user, "admin"):
                        return
                    pid = int(m_prog.group(1))
                    with ctx.db.transaction() as conn:
                        existing = conn.execute("SELECT id, title FROM assistance_programs WHERE id = ?", (pid,)).fetchone()
                        if not existing:
                            self._send_json(404, {"error": "Assistance program not found."})
                            return
                        conn.execute("DELETE FROM assistance_records WHERE program_id = ?", (pid,))
                        conn.execute("DELETE FROM assistance_programs WHERE id = ?", (pid,))
                        ctx.db.log_audit(user["id"], user["username"], "DELETE_PROGRAM", "Community Assistance", pid, f"Deleted program {existing['title']}", conn)
                    ctx.hash_index.sync()
                    self._send_json(200, {"ok": True})
                    return

                if method == "GET" and path == "/api/assistance/records":
                    self._handle_list_assistance(query)
                    return
                if method == "POST" and path == "/api/assistance/records":
                    if not self._require_role(user, "admin", "staff"):
                        return
                    self._handle_create_assistance(user)
                    return
                m = re.match(r"^/api/assistance/records/(\d+)$", path)
                if m and method == "DELETE":
                    if not self._require_role(user, "admin"):
                        return
                    with ctx.db.transaction() as conn:
                        conn.execute("DELETE FROM assistance_records WHERE id = ?", (int(m.group(1)),))
                    ctx.hash_index.sync()
                    self._send_json(200, {"ok": True})
                    return

                if method == "GET" and path == "/api/vaccinations":
                    if not self._require_role(user, "admin", "health_officer"):
                        return
                    q = _str_param(query, "q")
                    with ctx.db.transaction() as conn:
                        if q:
                            like = f"%{q}%"
                            rows = conn.execute(
                                """
                                SELECT v.*, i.rbi_id, i.first_name || ' ' || i.last_name AS inhabitant_name, i.birthdate, i.sex, p.name AS purok_name
                                FROM vaccination_records v
                                JOIN inhabitants i ON v.inhabitant_id = i.id
                                LEFT JOIN households h ON i.household_id = h.id
                                LEFT JOIN puroks p ON h.purok_id = p.id
                                WHERE i.first_name LIKE ? OR i.last_name LIKE ? OR i.rbi_id LIKE ? OR v.vaccine_name LIKE ?
                                ORDER BY v.date_administered DESC, v.id DESC
                                """,
                                (like, like, like, like),
                            ).fetchall()
                        else:
                            rows = conn.execute(
                                """
                                SELECT v.*, i.rbi_id, i.first_name || ' ' || i.last_name AS inhabitant_name, i.birthdate, i.sex, p.name AS purok_name
                                FROM vaccination_records v
                                JOIN inhabitants i ON v.inhabitant_id = i.id
                                LEFT JOIN households h ON i.household_id = h.id
                                LEFT JOIN puroks p ON h.purok_id = p.id
                                ORDER BY v.date_administered DESC, v.id DESC
                                """
                            ).fetchall()
                    self._send_json(200, {"records": [dict(r) for r in rows]})
                    return

                if method == "POST" and path == "/api/vaccinations":
                    if not self._require_role(user, "admin", "health_officer"):
                        return
                    b = self._read_json()
                    inh_id = int(b.get("inhabitant_id") or 0)
                    if not inh_id or not str(b.get("vaccine_name", "")).strip() or not str(b.get("dose_number", "")).strip():
                        self._send_json(400, {"error": "Resident, vaccine name, and dose number are required."})
                        return
                    with ctx.db.transaction() as conn:
                        cur = conn.execute(
                            """
                            INSERT INTO vaccination_records (
                                inhabitant_id, vaccine_name, dose_number, date_administered, next_due_date,
                                administered_by, facility, lot_number, adverse_reaction, remarks, recorded_by
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                inh_id,
                                str(b["vaccine_name"]).strip(),
                                str(b["dose_number"]).strip(),
                                str(b.get("date_administered") or datetime.date.today().isoformat()),
                                str(b.get("next_due_date", "")).strip(),
                                str(b.get("administered_by", "")).strip(),
                                str(b.get("facility", "Brgy. Bayan Health Station")).strip(),
                                str(b.get("lot_number", "")).strip(),
                                str(b.get("adverse_reaction", "None")).strip(),
                                str(b.get("remarks", "")).strip(),
                                user["id"],
                            ),
                        )
                        vid = int(cur.lastrowid)
                        ctx.db.log_audit(user["id"], user["username"], "RECORD_VACCINATION", "Health & Vaccination", vid, f"{b['vaccine_name']} ({b['dose_number']})", conn)
                    ctx.hash_index.sync()
                    self._send_json(201, {"id": vid})
                    return

                m = re.match(r"^/api/vaccinations/(\d+)$", path)
                if m and method == "DELETE":
                    if not self._require_role(user, "admin", "health_officer"):
                        return
                    with ctx.db.transaction() as conn:
                        conn.execute("DELETE FROM vaccination_records WHERE id = ?", (int(m.group(1)),))
                    ctx.hash_index.sync()
                    self._send_json(200, {"ok": True})
                    return

                if method == "GET" and path == "/api/deaths":
                    flt = _str_param(query, "filter", "all")
                    clause = "WHERE d.is_resident = 1" if flt == "resident" else ("WHERE d.is_resident = 0" if flt == "non_resident" else "")
                    with ctx.db.transaction() as conn:
                        rows = conn.execute(
                            f"SELECT d.*, i.rbi_id, i.residency_status FROM death_registry d LEFT JOIN inhabitants i ON d.inhabitant_id = i.id {clause} ORDER BY d.date_of_death DESC, d.id DESC"
                        ).fetchall()
                    self._send_json(200, {"records": [dict(r) for r in rows]})
                    return

                if method == "POST" and path == "/api/deaths":
                    if not self._require_role(user, "admin", "staff", "health_officer"):
                        return
                    self._handle_create_death(user)
                    return

                m = re.match(r"^/api/reports/form-a/(\d+)$", path)
                if m and method == "GET":
                    self._handle_report_form_a(int(m.group(1)))
                    return
                m = re.match(r"^/api/reports/form-b/(\d+)$", path)
                if m and method == "GET":
                    self._handle_report_form_b(int(m.group(1)))
                    return
                if method == "GET" and path == "/api/reports/form-c":
                    self._handle_report_form_c()
                    return
                if method == "GET" and path == "/api/reports/official-lists":
                    self._handle_official_lists(user, query)
                    return
                if method == "POST" and path == "/api/reports/excel":
                    body = self._read_json()
                    filename = re.sub(r"[^a-zA-Z0-9._-]", "_", str(body.get("filename") or "rbi_report.xlsx"))
                    if not filename.endswith(".xlsx"):
                        filename += ".xlsx"
                    xlsx_bytes = build_xlsx_bytes(
                        sheet_name=str(body.get("sheet_name") or "Report"),
                        title=str(body.get("title") or "RBI Report"),
                        headers=[str(h) for h in (body.get("headers") or [])],
                        rows=[list(r) for r in (body.get("rows") or [])],
                        subtitle=str(body.get("subtitle") or ""),
                        footer_note=str(body.get("footer_note") or ""),
                    )
                    self._send_bytes(
                        200,
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        xlsx_bytes,
                        filename,
                    )
                    return

                m = re.match(r"^/api/export/([a-z]+)/preview$", path)
                if m and method == "GET":
                    self._handle_export(user, m.group(1), query, preview=True)
                    return
                m = re.match(r"^/api/export/([a-z]+)$", path)
                if m and method == "GET":
                    self._handle_export(user, m.group(1), query, preview=False)
                    return
                if method == "POST" and path == "/api/import/xlsx-to-csv":
                    if not self._require_role(user, "admin", "staff"):
                        return
                    self._handle_xlsx_to_csv()
                    return
                if method == "POST" and path == "/api/import/inhabitants":
                    if not self._require_role(user, "admin", "staff"):
                        return
                    self._handle_import_inhabitants(user)
                    return

                if method == "GET" and path == "/api/backups":
                    if not self._require_role(user, "admin"):
                        return
                    self._handle_list_backups()
                    return
                if method == "POST" and path == "/api/backups":
                    if not self._require_role(user, "admin"):
                        return
                    b = self._read_json()
                    dest = ctx.db.create_backup(str(b.get("label", "manual")))
                    ctx.db.log_audit(user["id"], user["username"], "CREATE_BACKUP", "Backup & Recovery", dest.name, "Created SQLite3 snapshot")
                    st = dest.stat()
                    self._send_json(201, {
                        "filename": dest.name,
                        "sizeBytes": st.st_size,
                        "createdAt": datetime.datetime.fromtimestamp(st.st_mtime, datetime.timezone.utc).isoformat(),
                    })
                    return
                if method == "POST" and path == "/api/backups/upload-restore":
                    if not self._require_role(user, "admin"):
                        return
                    raw = self._read_body_bytes()
                    if len(raw) < 100:
                        self._send_json(400, {"error": "Uploaded SQLite file is empty or invalid."})
                        return
                    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tf:
                        tf.write(raw)
                        tmp_path = Path(tf.name)
                    try:
                        safety = ctx.db.restore_backup(tmp_path)
                        ctx.hash_index.sync()
                        ctx.db.log_audit(user["id"], user["username"], "UPLOAD_RESTORE", "Backup & Recovery", "rbi.db", "Restored uploaded .db")
                        self._send_json(200, {"ok": True, "safetyBackup": safety.name})
                    except Exception as exc:
                        self._send_json(400, {"error": str(exc)})
                    finally:
                        if tmp_path.exists():
                            tmp_path.unlink()
                    return

                m = re.match(r"^/api/backups/([^/]+)/download$", path)
                if m and method == "GET":
                    if not self._require_role(user, "admin"):
                        return
                    fname = urllib.parse.unquote(m.group(1))
                    target = self._safe_backup(fname)
                    if not target or not target.exists():
                        self._send_json(404, {"error": "Backup file not found."})
                        return
                    self._send_bytes(200, "application/x-sqlite3", target.read_bytes(), target.name)
                    return

                m = re.match(r"^/api/backups/([^/]+)/restore$", path)
                if m and method == "POST":
                    if not self._require_role(user, "admin"):
                        return
                    fname = urllib.parse.unquote(m.group(1))
                    target = self._safe_backup(fname)
                    if not target or not target.exists():
                        self._send_json(404, {"error": "Backup file not found."})
                        return
                    try:
                        safety = ctx.db.restore_backup(target)
                        ctx.hash_index.sync()
                        ctx.db.log_audit(user["id"], user["username"], "RESTORE_BACKUP", "Backup & Recovery", target.name, f"Restored (safety: {safety.name})")
                        self._send_json(200, {"ok": True, "safetyBackup": safety.name})
                    except Exception as exc:
                        self._send_json(400, {"error": str(exc)})
                    return

                if method == "GET" and path == "/api/desktop-package/download":
                    buf = io.BytesIO()
                    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
                        for p in sorted(PROJECT_ROOT.rglob("*.py")):
                            rel_parts = p.relative_to(PROJECT_ROOT).parts
                            if (
                                "__pycache__" in rel_parts
                                or ".venv" in rel_parts
                                or "data" in rel_parts
                                or "web" in rel_parts
                                or "assets" in rel_parts
                            ):
                                continue
                            zf.write(p, Path("rbi") / p.relative_to(PROJECT_ROOT))
                    self._send_bytes(200, "application/zip", buf.getvalue(), "RBI SYSTEM.zip")
                    return

                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown endpoint: {method} {path}"})
            except Exception as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

        def _safe_backup(self, filename: str) -> Path | None:
            if not re.match(r"^[a-zA-Z0-9._-]+\.db$", filename):
                return None
            resolved = (ctx.db.backups_dir / filename).resolve()
            if resolved.parent != ctx.db.backups_dir.resolve():
                return None
            return resolved

        def _handle_dashboard(self) -> None:
            with ctx.db.transaction() as conn:
                inhabitants = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT id, birthdate, sex, civil_status, voter_status, is_pwd, is_senior, is_solo_parent, is_4ps, is_ofw, residency_status, household_id FROM inhabitants"
                    ).fetchall()
                ]
                active = [i for i in inhabitants if i["residency_status"] == "Active"]
                transferred = [i for i in inhabitants if i["residency_status"] == "Transferred Out"]
                deceased = [i for i in inhabitants if i["residency_status"] == "Deceased"]
                unassigned = [i for i in inhabitants if i["residency_status"] == "Unassigned"]

                male = female = voters = seniors = pwds = solo_parents = four_ps = ofws = 0
                age_buckets = {"0-5": 0, "6-17": 0, "18-35": 0, "36-59": 0, "60+": 0}
                civil_counts: dict[str, int] = {}
                active_demo: list[dict[str, Any]] = []

                for r in active:
                    if r["sex"] == "Male":
                        male += 1
                    else:
                        female += 1
                    if r["voter_status"] == "Registered":
                        voters += 1
                    age = compute_age(r["birthdate"])
                    active_demo.append({"age": age, "sex": "Male" if r["sex"] == "Male" else "Female"})
                    if r["is_senior"] or age >= 60:
                        seniors += 1
                    if r["is_pwd"]:
                        pwds += 1
                    if r["is_solo_parent"]:
                        solo_parents += 1
                    if r["is_4ps"]:
                        four_ps += 1
                    if r["is_ofw"]:
                        ofws += 1
                    if age <= 5:
                        age_buckets["0-5"] += 1
                    elif age <= 17:
                        age_buckets["6-17"] += 1
                    elif age <= 35:
                        age_buckets["18-35"] += 1
                    elif age <= 59:
                        age_buckets["36-59"] += 1
                    else:
                        age_buckets["60+"] += 1
                    cs = r["civil_status"] or "Single"
                    civil_counts[cs] = civil_counts.get(cs, 0) + 1

                totals = {
                    "activePopulation": len(active),
                    "totalProfiles": len(inhabitants),
                    "transferredOut": len(transferred),
                    "deceasedResidents": len(deceased),
                    "unassignedResidents": len(unassigned),
                    "households": conn.execute("SELECT COUNT(*) FROM households WHERE status = 'active'").fetchone()[0],
                    "families": conn.execute("SELECT COUNT(*) FROM families WHERE status = 'active'").fetchone()[0],
                    "puroks": conn.execute("SELECT COUNT(*) FROM puroks").fetchone()[0],
                    "male": male,
                    "female": female,
                    "voters": voters,
                    "seniors": seniors,
                    "pwds": pwds,
                    "soloParents": solo_parents,
                    "fourPs": four_ps,
                    "ofws": ofws,
                    "assistanceDistributed": conn.execute("SELECT COUNT(*) FROM assistance_records").fetchone()[0],
                    "activePrograms": conn.execute("SELECT COUNT(*) FROM assistance_programs WHERE status = 'Active'").fetchone()[0],
                    "vaccinationsRecorded": conn.execute("SELECT COUNT(*) FROM vaccination_records").fetchone()[0],
                    "deathRecords": conn.execute("SELECT COUNT(*) FROM death_registry").fetchone()[0],
                }
                purok_breakdown = [
                    dict(r)
                    for r in conn.execute(
                        """
                        SELECT p.id, p.name, p.leader_name,
                            COUNT(DISTINCT CASE WHEN h.status = 'active' THEN h.id END) AS households,
                            COUNT(DISTINCT CASE WHEN f.status = 'active' THEN f.id END) AS families,
                            COUNT(DISTINCT CASE WHEN i.residency_status = 'Active' THEN i.id END) AS residents
                        FROM puroks p
                        LEFT JOIN households h ON h.purok_id = p.id
                        LEFT JOIN families f ON f.household_id = h.id
                        LEFT JOIN inhabitants i ON i.household_id = h.id
                        GROUP BY p.id ORDER BY p.name COLLATE NOCASE ASC
                        """
                    ).fetchall()
                ]
                recent_activity = [dict(r) for r in conn.execute("SELECT id, username, action, module, target_id, details, created_at FROM audit_logs ORDER BY id DESC LIMIT 8").fetchall()]
                recent_transfers = [dict(r) for r in conn.execute("SELECT id, transfer_type, subject_name, destination_external, reason, transfer_date FROM transfers ORDER BY id DESC LIMIT 5").fetchall()]

            self._send_json(200, {
                "totals": totals,
                "purokBreakdown": purok_breakdown,
                "activeDemographics": active_demo,
                "ageDistribution": [{"group": k, "count": v} for k, v in age_buckets.items()],
                "civilStatusDistribution": [{"status": k, "count": v} for k, v in civil_counts.items()],
                "sectorDistribution": [
                    {"sector": "Registered Voters", "count": voters},
                    {"sector": "Senior Citizens", "count": seniors},
                    {"sector": "4Ps Beneficiaries", "count": four_ps},
                    {"sector": "Solo Parents", "count": solo_parents},
                    {"sector": "PWD Residents", "count": pwds},
                    {"sector": "OFW Members", "count": ofws},
                ],
                "recentActivity": recent_activity,
                "recentTransfers": recent_transfers,
            })

        def _handle_list_inhabitants(self, query: dict[str, list[str]]) -> None:
            q = _str_param(query, "q")
            purok_id = _int_param(query, "purok_id")
            hh_id = _int_param(query, "household_id")
            fam_id = _int_param(query, "family_id")
            sex = _str_param(query, "sex")
            status = _str_param(query, "status")
            sector = _str_param(query, "sector")

            clauses: list[str] = []
            params: list[Any] = []
            if q:
                like = f"%{q}%"
                clauses.append("(i.rbi_id LIKE ? OR i.last_name LIKE ? OR i.first_name LIKE ? OR i.middle_name LIKE ? OR h.household_number LIKE ? OR h.address LIKE ?)")
                params.extend([like] * 6)
            if purok_id > 0:
                clauses.append("h.purok_id = ?")
                params.append(purok_id)
            if hh_id > 0:
                clauses.append("i.household_id = ?")
                params.append(hh_id)
            if fam_id > 0:
                clauses.append("i.family_id = ?")
                params.append(fam_id)
            if sex in ("Male", "Female"):
                clauses.append("i.sex = ?")
                params.append(sex)
            if status in ("Active", "Transferred Out", "Unassigned", "Deceased"):
                clauses.append("i.residency_status = ?")
                params.append(status)
            sector_map = {
                "senior": "i.is_senior = 1",
                "pwd": "i.is_pwd = 1",
                "solo_parent": "i.is_solo_parent = 1",
                "4ps": "i.is_4ps = 1",
                "voter": "i.voter_status = 'Registered'",
                "ofw": "i.is_ofw = 1",
            }
            if sector in sector_map:
                clauses.append(sector_map[sector])

            where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            with ctx.db.transaction() as conn:
                rows = conn.execute(
                    f"""
                    SELECT i.*, h.household_number, h.address AS household_address, h.purok_id,
                           p.name AS purok_name, f.family_code, f.family_name
                    FROM inhabitants i
                    LEFT JOIN households h ON i.household_id = h.id
                    LEFT JOIN puroks p ON h.purok_id = p.id
                    LEFT JOIN families f ON i.family_id = f.id
                    {where_sql}
                    ORDER BY i.last_name ASC, i.first_name ASC
                    """,
                    params,
                ).fetchall()
            enriched = [{**dict(r), "age": compute_age(r["birthdate"])} for r in rows]
            self._send_json(200, {"inhabitants": enriched})

        def _handle_get_inhabitant(self, user: dict[str, Any], inh_id: int) -> None:
            with ctx.db.transaction() as conn:
                row = conn.execute(
                    """
                    SELECT i.*, h.household_number, h.address AS household_address, h.purok_id,
                           p.name AS purok_name, f.family_code, f.family_name
                    FROM inhabitants i
                    LEFT JOIN households h ON i.household_id = h.id
                    LEFT JOIN puroks p ON h.purok_id = p.id
                    LEFT JOIN families f ON i.family_id = f.id
                    WHERE i.id = ?
                    """,
                    (inh_id,),
                ).fetchone()
                if not row:
                    self._send_json(404, {"error": "Inhabitant record not found."})
                    return
                inh = {**dict(row), "age": compute_age(row["birthdate"])}
                transfers = [
                    dict(r)
                    for r in conn.execute(
                        """
                        SELECT t.*, fp.name AS from_purok_name, tp.name AS to_purok_name,
                               fh.household_number AS from_household_number, th.household_number AS to_household_number
                        FROM transfers t
                        LEFT JOIN puroks fp ON t.from_purok_id = fp.id
                        LEFT JOIN puroks tp ON t.to_purok_id = tp.id
                        LEFT JOIN households fh ON t.from_household_id = fh.id
                        LEFT JOIN households th ON t.to_household_id = th.id
                        WHERE t.transfer_type = 'resident' AND t.subject_id = ?
                        ORDER BY t.transfer_date DESC, t.id DESC
                        """,
                        (inh_id,),
                    ).fetchall()
                ]
                assistance = [
                    dict(r)
                    for r in conn.execute(
                        """
                        SELECT ar.*, ap.title AS program_title, ap.category AS program_category
                        FROM assistance_records ar
                        JOIN assistance_programs ap ON ar.program_id = ap.id
                        WHERE ar.inhabitant_id = ? OR (ar.family_id IS NOT NULL AND ar.family_id = ?) OR (ar.household_id IS NOT NULL AND ar.household_id = ?)
                        ORDER BY ar.date_given DESC
                        """,
                        (inh_id, inh.get("family_id") or -1, inh.get("household_id") or -1),
                    ).fetchall()
                ]
                death_row = conn.execute("SELECT * FROM death_registry WHERE inhabitant_id = ? LIMIT 1", (inh_id,)).fetchone()
                can_health = user.get("role") in ("admin", "health_officer")
                vax = (
                    [dict(r) for r in conn.execute("SELECT * FROM vaccination_records WHERE inhabitant_id = ? ORDER BY date_administered DESC", (inh_id,)).fetchall()]
                    if can_health
                    else None
                )
            self._send_json(200, {
                "inhabitant": inh,
                "transfers": transfers,
                "assistance": assistance,
                "deathRecord": dict(death_row) if death_row else None,
                "vaccinations": vax,
            })

        def _find_duplicate_inhabitant(
            self,
            conn: Any,
            last_name: str,
            first_name: str,
            middle_name: str,
            suffix: str,
            birthdate: str,
            exclude_id: int | None = None,
        ) -> dict[str, Any] | None:
            sql = (
                "SELECT id, rbi_id FROM inhabitants "
                "WHERE LOWER(TRIM(last_name)) = LOWER(TRIM(?)) "
                "AND LOWER(TRIM(first_name)) = LOWER(TRIM(?)) "
                "AND LOWER(TRIM(COALESCE(middle_name, ''))) = LOWER(TRIM(?)) "
                "AND LOWER(TRIM(COALESCE(suffix, ''))) = LOWER(TRIM(?)) "
                "AND TRIM(birthdate) = TRIM(?)"
            )
            params: list[Any] = [last_name, first_name, middle_name, suffix, birthdate]
            if exclude_id is not None:
                sql += " AND id != ?"
                params.append(exclude_id)
            sql += " LIMIT 1"
            row = conn.execute(sql, tuple(params)).fetchone()
            return dict(row) if row else None

        def _handle_create_inhabitant(self, user: dict[str, Any]) -> None:
            b = self._read_json()
            last_name = str(b.get("last_name", "")).strip()
            first_name = str(b.get("first_name", "")).strip()
            middle_name = str(b.get("middle_name", "")).strip()
            suffix = str(b.get("suffix", "")).strip()
            birthdate = str(b.get("birthdate", "")).strip()
            sex = b.get("sex") if b.get("sex") in ("Male", "Female") else ""
            if not last_name or not first_name or not birthdate or not sex:
                self._send_json(400, {"error": "Last name, first name, birthdate, and sex are required."})
                return

            ctx.hash_index.sync()
            manual_id = str(b.get("rbi_id", "")).strip()
            if manual_id and ctx.hash_index.is_duplicate_resident_id(manual_id):
                self._send_json(409, {"error": f'Duplicate resident ID "{manual_id}". Each resident must have a unique ID.'})
                return

            hh_id = int(b["household_id"]) if b.get("household_id") else None
            fam_id = int(b["family_id"]) if b.get("family_id") else None
            age = compute_age(birthdate)
            is_senior = 1 if (b.get("is_senior") or age >= 60) else 0
            status = b.get("residency_status") if b.get("residency_status") in ("Active", "Transferred Out", "Unassigned", "Deceased") else ("Active" if hh_id else "Unassigned")
            rel_to_head = str(b.get("relationship_to_head", "Head")).strip() or "Head"
            rel_cat = infer_relationship_category(rel_to_head, b.get("relationship_category"))

            with ctx.db.transaction() as conn:
                dup = self._find_duplicate_inhabitant(conn, last_name, first_name, middle_name, suffix, birthdate)
                if dup:
                    mid_s = f" {middle_name}" if middle_name else ""
                    suf_s = f" {suffix}" if suffix else ""
                    self._send_json(
                        409,
                        {"error": f'Duplicate resident detected: "{last_name}, {first_name}{mid_s}{suf_s}" (born {birthdate}) is already registered under {dup["rbi_id"]}.'},
                    )
                    return
                rbi_id = manual_id or ctx.next_rbi_id(conn)
                cur = conn.execute(
                    """
                    INSERT INTO inhabitants (
                        rbi_id, last_name, first_name, middle_name, suffix, birthdate, place_of_birth,
                        sex, civil_status, citizenship, religion, occupation, educational_attainment,
                        contact_number, email, philhealth_no, voter_status, is_pwd, is_senior,
                        is_solo_parent, is_4ps, is_ofw, household_id, family_id, relationship_to_head,
                        relationship_category, residency_status, mother_maiden_name, father_name, notes,
                        philsys_no, resident_type, gender, blood_type, height_m, weight_kg, complexion,
                        resident_voter, last_voted_year, ethnicity, education_status, employment_status,
                        telephone_number, is_osc, is_osy, is_ip
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        rbi_id, last_name, first_name, str(b.get("middle_name", "")).strip(), str(b.get("suffix", "")).strip(),
                        birthdate, str(b.get("place_of_birth", "")).strip(), sex, str(b.get("civil_status", "Single")).strip(),
                        str(b.get("citizenship", "Filipino")).strip(), str(b.get("religion", "")).strip(),
                        str(b.get("occupation", "")).strip(), str(b.get("educational_attainment", "")).strip(),
                        str(b.get("contact_number", "")).strip(), str(b.get("email", "")).strip(),
                        str(b.get("philhealth_no", "")).strip(), str(b.get("voter_status", "Unregistered")).strip(),
                        1 if b.get("is_pwd") else 0, is_senior, 1 if b.get("is_solo_parent") else 0,
                        1 if b.get("is_4ps") else 0, 1 if b.get("is_ofw") else 0, hh_id, fam_id, rel_to_head, rel_cat,
                        status, str(b.get("mother_maiden_name", "")).strip(), str(b.get("father_name", "")).strip(),
                        str(b.get("notes", "")).strip(), str(b.get("philsys_no", "")).strip(),
                        str(b.get("resident_type", "Permanent")).strip(), str(b.get("gender", "")).strip(),
                        str(b.get("blood_type", "")).strip(), str(b.get("height_m", "")).strip(),
                        str(b.get("weight_kg", "")).strip(), str(b.get("complexion", "")).strip(),
                        str(b.get("resident_voter") or ("Yes" if str(b.get("voter_status", "")) == "Registered" else "No")).strip(),
                        str(b.get("last_voted_year", "")).strip(), str(b.get("ethnicity", "")).strip(),
                        str(b.get("education_status", "")).strip(), str(b.get("employment_status", "")).strip(),
                        str(b.get("telephone_number", "")).strip(), 1 if b.get("is_osc") else 0,
                        1 if b.get("is_osy") else 0, 1 if b.get("is_ip") else 0,
                    ),
                )
                nid = int(cur.lastrowid)
                if fam_id and rel_to_head.lower() == "head":
                    conn.execute("UPDATE families SET head_inhabitant_id = ?, updated_at = datetime('now') WHERE id = ?", (nid, fam_id))
                ctx.db.log_audit(user["id"], user["username"], "CREATE_INHABITANT", "Inhabitants", rbi_id, f"Registered {first_name} {last_name}", conn)
            ctx.hash_index.sync()
            self._send_json(201, {"id": nid, "rbi_id": rbi_id})

        def _handle_update_inhabitant(self, user: dict[str, Any], inh_id: int) -> None:
            b = self._read_json()
            with ctx.db.transaction() as conn:
                ex_row = conn.execute("SELECT * FROM inhabitants WHERE id = ?", (inh_id,)).fetchone()
                if not ex_row:
                    self._send_json(404, {"error": "Inhabitant not found."})
                    return
                ex = dict(ex_row)
                hh_id = None if b.get("household_id") in ("", None) and "household_id" in b else (int(b["household_id"]) if b.get("household_id") else ex["household_id"])
                fam_id = None if b.get("family_id") in ("", None) and "family_id" in b else (int(b["family_id"]) if b.get("family_id") else ex["family_id"])
                rel_to_head = str(b.get("relationship_to_head", ex["relationship_to_head"])).strip()
                rel_cat = infer_relationship_category(rel_to_head, b.get("relationship_category"))
                status = b.get("residency_status") if b.get("residency_status") in ("Active", "Transferred Out", "Unassigned", "Deceased") else ex["residency_status"]
                fn = str(b.get("first_name", ex["first_name"])).strip()
                ln = str(b.get("last_name", ex["last_name"])).strip()
                mn = str(b.get("middle_name", ex.get("middle_name", ""))).strip()
                suf = str(b.get("suffix", ex.get("suffix", ""))).strip()
                bd = str(b.get("birthdate", ex["birthdate"])).strip()
                dup = self._find_duplicate_inhabitant(conn, ln, fn, mn, suf, bd, exclude_id=inh_id)
                if dup:
                    mid_s = f" {mn}" if mn else ""
                    suf_s = f" {suf}" if suf else ""
                    self._send_json(
                        409,
                        {"error": f'Duplicate resident detected: "{ln}, {fn}{mid_s}{suf_s}" (born {bd}) already exists under {dup["rbi_id"]}.'},
                    )
                    return

                conn.execute(
                    """
                    UPDATE inhabitants SET
                        last_name=?, first_name=?, middle_name=?, suffix=?, birthdate=?, place_of_birth=?,
                        sex=?, civil_status=?, citizenship=?, religion=?, occupation=?, educational_attainment=?,
                        contact_number=?, email=?, philhealth_no=?, voter_status=?, is_pwd=?, is_senior=?,
                        is_solo_parent=?, is_4ps=?, is_ofw=?, household_id=?, family_id=?, relationship_to_head=?,
                        relationship_category=?, residency_status=?, mother_maiden_name=?, father_name=?, notes=?,
                        philsys_no=?, resident_type=?, gender=?, blood_type=?, height_m=?, weight_kg=?,
                        complexion=?, resident_voter=?, last_voted_year=?, ethnicity=?, education_status=?,
                        employment_status=?, telephone_number=?, is_osc=?, is_osy=?, is_ip=?,
                        updated_at=datetime('now')
                    WHERE id=?
                    """,
                    (
                        ln, fn, mn, suf, bd,
                        str(b.get("place_of_birth", ex.get("place_of_birth", ""))).strip(),
                        b.get("sex") if b.get("sex") in ("Male", "Female") else ex["sex"],
                        str(b.get("civil_status", ex.get("civil_status", "Single"))).strip(),
                        str(b.get("citizenship", ex.get("citizenship", "Filipino"))).strip(),
                        str(b.get("religion", ex.get("religion", ""))).strip(),
                        str(b.get("occupation", ex.get("occupation", ""))).strip(),
                        str(b.get("educational_attainment", ex.get("educational_attainment", ""))).strip(),
                        str(b.get("contact_number", ex.get("contact_number", ""))).strip(),
                        str(b.get("email", ex.get("email", ""))).strip(),
                        str(b.get("philhealth_no", ex.get("philhealth_no", ""))).strip(),
                        str(b.get("voter_status", ex.get("voter_status", "Unregistered"))).strip(),
                        (1 if b["is_pwd"] else 0) if "is_pwd" in b else ex["is_pwd"],
                        (1 if b["is_senior"] else 0) if "is_senior" in b else ex["is_senior"],
                        (1 if b["is_solo_parent"] else 0) if "is_solo_parent" in b else ex["is_solo_parent"],
                        (1 if b["is_4ps"] else 0) if "is_4ps" in b else ex["is_4ps"],
                        (1 if b["is_ofw"] else 0) if "is_ofw" in b else ex["is_ofw"],
                        hh_id, fam_id, rel_to_head, rel_cat, status,
                        str(b.get("mother_maiden_name", ex.get("mother_maiden_name", ""))).strip(),
                        str(b.get("father_name", ex.get("father_name", ""))).strip(),
                        str(b.get("notes", ex.get("notes", ""))).strip(),
                        str(b.get("philsys_no", ex.get("philsys_no", ""))).strip(),
                        str(b.get("resident_type", ex.get("resident_type", "Permanent"))).strip(),
                        str(b.get("gender", ex.get("gender", ""))).strip(),
                        str(b.get("blood_type", ex.get("blood_type", ""))).strip(),
                        str(b.get("height_m", ex.get("height_m", ""))).strip(),
                        str(b.get("weight_kg", ex.get("weight_kg", ""))).strip(),
                        str(b.get("complexion", ex.get("complexion", ""))).strip(),
                        str(b.get("resident_voter", ex.get("resident_voter", "No"))).strip(),
                        str(b.get("last_voted_year", ex.get("last_voted_year", ""))).strip(),
                        str(b.get("ethnicity", ex.get("ethnicity", ""))).strip(),
                        str(b.get("education_status", ex.get("education_status", ""))).strip(),
                        str(b.get("employment_status", ex.get("employment_status", ""))).strip(),
                        str(b.get("telephone_number", ex.get("telephone_number", ""))).strip(),
                        (1 if b["is_osc"] else 0) if "is_osc" in b else ex.get("is_osc", 0),
                        (1 if b["is_osy"] else 0) if "is_osy" in b else ex.get("is_osy", 0),
                        (1 if b["is_ip"] else 0) if "is_ip" in b else ex.get("is_ip", 0),
                        inh_id,
                    ),
                )
                ctx.db.log_audit(user["id"], user["username"], "UPDATE_INHABITANT", "Inhabitants", ex["rbi_id"], f"Updated {fn} {ln}", conn)
            ctx.hash_index.sync()
            self._send_json(200, {"ok": True})

        def _handle_deduplicate_inhabitants(self, user: dict[str, Any]) -> None:
            removed = 0
            skipped_linked = 0
            with ctx.db.transaction() as conn:
                rows = conn.execute(
                    "SELECT id, rbi_id, last_name, first_name, middle_name, suffix, birthdate FROM inhabitants ORDER BY id ASC"
                ).fetchall()
                seen: set[str] = set()
                for r in rows:
                    key = "|".join(
                        str(v or "").strip().lower()
                        for v in (r["last_name"], r["first_name"], r["middle_name"], r["suffix"], r["birthdate"])
                    )
                    if key in seen:
                        vax_c = conn.execute("SELECT COUNT(*) FROM vaccination_records WHERE inhabitant_id = ?", (r["id"],)).fetchone()[0]
                        death_c = conn.execute("SELECT COUNT(*) FROM death_registry WHERE inhabitant_id = ?", (r["id"],)).fetchone()[0]
                        if vax_c > 0 or death_c > 0:
                            skipped_linked += 1
                            continue
                        conn.execute("UPDATE families SET head_inhabitant_id = NULL WHERE head_inhabitant_id = ?", (r["id"],))
                        conn.execute("UPDATE households SET head_inhabitant_id = NULL WHERE head_inhabitant_id = ?", (r["id"],))
                        conn.execute("DELETE FROM inhabitants WHERE id = ?", (r["id"],))
                        removed += 1
                    else:
                        seen.add(key)
                if removed > 0:
                    ctx.db.log_audit(
                        user["id"],
                        user["username"],
                        "DEDUPLICATE_INHABITANTS",
                        "Inhabitants",
                        "inhabitants",
                        f"Removed {removed} duplicate inhabitant record(s)",
                        conn,
                    )
            if removed > 0:
                ctx.hash_index.sync()
            self._send_json(200, {"removedCount": removed, "skippedLinkedCount": skipped_linked})

        def _handle_delete_inhabitant(self, user: dict[str, Any], inh_id: int) -> None:
            with ctx.db.transaction() as conn:
                ex = conn.execute("SELECT id, rbi_id, first_name, last_name FROM inhabitants WHERE id = ?", (inh_id,)).fetchone()
                if not ex:
                    self._send_json(404, {"error": "Inhabitant not found."})
                    return
                vax_c = conn.execute("SELECT COUNT(*) FROM vaccination_records WHERE inhabitant_id = ?", (inh_id,)).fetchone()[0]
                death_c = conn.execute("SELECT COUNT(*) FROM death_registry WHERE inhabitant_id = ?", (inh_id,)).fetchone()[0]
                if vax_c > 0 or death_c > 0:
                    self._send_json(
                        409,
                        {"error": "Cannot delete a resident who has linked vaccination or death registry records. Remove those records first."},
                    )
                    return
                conn.execute("UPDATE families SET head_inhabitant_id = NULL WHERE head_inhabitant_id = ?", (inh_id,))
                conn.execute("UPDATE households SET head_inhabitant_id = NULL WHERE head_inhabitant_id = ?", (inh_id,))
                conn.execute("DELETE FROM inhabitants WHERE id = ?", (inh_id,))
                ctx.db.log_audit(
                    user["id"],
                    user["username"],
                    "DELETE_INHABITANT",
                    "Inhabitants",
                    ex["rbi_id"],
                    f"Deleted resident {ex['first_name']} {ex['last_name']}",
                    conn,
                )
            ctx.hash_index.sync()
            self._send_json(200, {"ok": True})

        def _handle_list_households(self, query: dict[str, list[str]]) -> None:
            purok_id = _int_param(query, "purok_id")
            q = _str_param(query, "q")
            clauses: list[str] = []
            params: list[Any] = []
            if purok_id > 0:
                clauses.append("h.purok_id = ?")
                params.append(purok_id)
            if q:
                like = f"%{q}%"
                clauses.append("(h.household_number LIKE ? OR h.address LIKE ? OR p.name LIKE ?)")
                params.extend([like, like, like])
            where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            with ctx.db.transaction() as conn:
                rows = conn.execute(
                    f"""
                    SELECT h.*, p.name AS purok_name,
                        (SELECT COUNT(*) FROM families f WHERE f.household_id = h.id AND f.status = 'active') AS family_count,
                        (SELECT COUNT(*) FROM inhabitants i WHERE i.household_id = h.id AND i.residency_status = 'Active') AS member_count,
                        COALESCE(
                            (SELECT ih.first_name || ' ' || ih.last_name FROM inhabitants ih WHERE ih.id = h.head_inhabitant_id),
                            (SELECT ih.first_name || ' ' || ih.last_name FROM families f JOIN inhabitants ih ON ih.id = f.head_inhabitant_id WHERE f.household_id = h.id AND f.head_inhabitant_id IS NOT NULL ORDER BY f.family_code ASC, f.id ASC LIMIT 1),
                            (SELECT ih.first_name || ' ' || ih.last_name FROM inhabitants ih LEFT JOIN families f ON ih.family_id = f.id WHERE ih.household_id = h.id AND ih.residency_status = 'Active'
                             ORDER BY CASE WHEN ih.relationship_to_head = 'Head' THEN 0 ELSE 1 END, CASE WHEN f.family_code IS NULL THEN 1 ELSE 0 END, f.family_code ASC, ih.id ASC LIMIT 1)
                        ) AS primary_head
                    FROM households h
                    JOIN puroks p ON h.purok_id = p.id
                    {where_sql}
                    ORDER BY p.id ASC, h.household_number ASC
                    """,
                    params,
                ).fetchall()
            self._send_json(200, {"households": [dict(r) for r in rows]})

        def _handle_get_household(self, user: dict[str, Any], hh_id: int) -> None:
            with ctx.db.transaction() as conn:
                hh = conn.execute(
                    """
                    SELECT h.*, p.name AS purok_name, p.leader_name AS purok_leader,
                        COALESCE(
                            (SELECT ih.first_name || ' ' || ih.last_name FROM inhabitants ih WHERE ih.id = h.head_inhabitant_id),
                            (SELECT ih.first_name || ' ' || ih.last_name FROM families f JOIN inhabitants ih ON ih.id = f.head_inhabitant_id WHERE f.household_id = h.id AND f.head_inhabitant_id IS NOT NULL ORDER BY f.family_code ASC, f.id ASC LIMIT 1),
                            (SELECT ih.first_name || ' ' || ih.last_name FROM inhabitants ih LEFT JOIN families f ON ih.family_id = f.id WHERE ih.household_id = h.id AND ih.residency_status = 'Active'
                             ORDER BY CASE WHEN ih.relationship_to_head = 'Head' THEN 0 ELSE 1 END, CASE WHEN f.family_code IS NULL THEN 1 ELSE 0 END, f.family_code ASC, ih.id ASC LIMIT 1)
                        ) AS primary_head,
                        COALESCE(
                            h.head_inhabitant_id,
                            (SELECT f.head_inhabitant_id FROM families f WHERE f.household_id = h.id AND f.head_inhabitant_id IS NOT NULL ORDER BY f.family_code ASC, f.id ASC LIMIT 1)
                        ) AS effective_head_id
                    FROM households h
                    JOIN puroks p ON h.purok_id = p.id
                    WHERE h.id = ?
                    """,
                    (hh_id,),
                ).fetchone()
                if not hh:
                    self._send_json(404, {"error": "Household not found."})
                    return
                families = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT f.*, (SELECT first_name || ' ' || last_name FROM inhabitants ih WHERE ih.id = f.head_inhabitant_id) AS head_name FROM families f WHERE f.household_id = ? ORDER BY f.family_code ASC",
                        (hh_id,),
                    ).fetchall()
                ]
                members = [
                    {**dict(r), "age": compute_age(r["birthdate"])}
                    for r in conn.execute(
                        """
                        SELECT i.*, f.family_code, f.family_name
                        FROM inhabitants i LEFT JOIN families f ON i.family_id = f.id
                        WHERE i.household_id = ?
                        ORDER BY f.id ASC, CASE WHEN i.relationship_to_head = 'Head' THEN 0 ELSE 1 END, i.last_name ASC
                        """,
                        (hh_id,),
                    ).fetchall()
                ]
                assistance = [
                    dict(r)
                    for r in conn.execute(
                        """
                        SELECT
                            ar.*,
                            COALESCE(
                                NULLIF(TRIM(ar.beneficiary_scope), ''),
                                CASE
                                    WHEN ar.inhabitant_id IS NOT NULL THEN 'Resident'
                                    WHEN ar.family_id IS NOT NULL THEN 'Family'
                                    ELSE 'Household'
                                END
                            ) AS beneficiary_scope,
                            ap.title AS program_title,
                            ap.category AS program_category,
                            f.family_code,
                            f.family_name,
                            h.household_number,
                            CASE
                                WHEN COALESCE(
                                    NULLIF(TRIM(ar.beneficiary_scope), ''),
                                    CASE
                                        WHEN ar.inhabitant_id IS NOT NULL THEN 'Resident'
                                        WHEN ar.family_id IS NOT NULL THEN 'Family'
                                        ELSE 'Household'
                                    END
                                ) = 'Household' THEN COALESCE('Household ' || h.household_number, 'Entire Household')
                                WHEN COALESCE(
                                    NULLIF(TRIM(ar.beneficiary_scope), ''),
                                    CASE
                                        WHEN ar.inhabitant_id IS NOT NULL THEN 'Resident'
                                        WHEN ar.family_id IS NOT NULL THEN 'Family'
                                        ELSE 'Household'
                                    END
                                ) = 'Family' THEN COALESCE(f.family_name || CASE WHEN f.family_code IS NOT NULL THEN ' (' || f.family_code || ')' ELSE '' END, 'Family')
                                ELSE COALESCE(i.first_name || ' ' || i.last_name, f.family_name, 'Entire Household')
                            END AS beneficiary_name
                        FROM assistance_records ar
                        JOIN assistance_programs ap ON ar.program_id = ap.id
                        LEFT JOIN inhabitants i ON ar.inhabitant_id = i.id
                        LEFT JOIN families f ON ar.family_id = f.id
                        LEFT JOIN households h ON ar.household_id = h.id
                        WHERE ar.household_id = ? OR i.household_id = ? OR f.household_id = ?
                        ORDER BY ar.date_given DESC, ar.id DESC
                        """,
                        (hh_id, hh_id, hh_id),
                    ).fetchall()
                ]
                can_health = user.get("role") in ("admin", "health_officer")
                vaccinations = (
                    [
                        dict(r)
                        for r in conn.execute(
                            """
                            SELECT v.*, i.rbi_id, i.first_name || ' ' || i.last_name AS inhabitant_name
                            FROM vaccination_records v JOIN inhabitants i ON v.inhabitant_id = i.id
                            WHERE i.household_id = ? ORDER BY v.date_administered DESC, v.id DESC
                            """,
                            (hh_id,),
                        ).fetchall()
                    ]
                    if can_health
                    else None
                )
            self._send_json(200, {
                "household": dict(hh),
                "families": families,
                "members": members,
                "assistance": assistance,
                "vaccinations": vaccinations,
                "vaccinationRestricted": not can_health,
            })

        def _handle_create_household(self, user: dict[str, Any]) -> None:
            b = self._read_json()
            purok_id = int(b.get("purok_id") or 0)
            address = str(b.get("address", "")).strip()
            if not purok_id or not address:
                self._send_json(400, {"error": "Purok and street address are required."})
                return
            head_id = int(b["head_inhabitant_id"]) if b.get("head_inhabitant_id") else None
            with ctx.db.transaction() as conn:
                hh_num = str(b.get("household_number", "")).strip()
                if not hh_num:
                    cnt = conn.execute("SELECT COUNT(*) FROM households WHERE purok_id = ?", (purok_id,)).fetchone()[0] + 1
                    hh_num = f"HH-{purok_id:02d}-{cnt:03d}"
                cur = conn.execute(
                    """
                    INSERT INTO households (
                        household_number, purok_id, address, house_ownership, water_source, toilet_facility,
                        electricity, status, notes, household_name, household_type, household_unit, monthly_income, head_inhabitant_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        hh_num, purok_id, address, str(b.get("house_ownership", "Owned")),
                        str(b.get("water_source", "Level III (Piped)")), str(b.get("toilet_facility", "Water-Sealed")),
                        0 if b.get("electricity") in (False, 0) else 1,
                        b.get("status") if b.get("status") in ("active", "vacant", "archived") else "active",
                        str(b.get("notes", "")).strip(), str(b.get("household_name", "")).strip(),
                        str(b.get("household_type", "Nuclear / Single Family")).strip(),
                        str(b.get("household_unit", "Single House")).strip(), float(b.get("monthly_income") or 0),
                        head_id,
                    ),
                )
                hid = int(cur.lastrowid)
                if head_id:
                    conn.execute(
                        "UPDATE inhabitants SET household_id=?, residency_status=CASE WHEN residency_status='Unassigned' THEN 'Active' ELSE residency_status END, updated_at=datetime('now') WHERE id=?",
                        (hid, head_id),
                    )
                ctx.db.log_audit(user["id"], user["username"], "CREATE_HOUSEHOLD", "Households", hh_num, f"Created {address}", conn)
            ctx.hash_index.sync()
            self._send_json(201, {"id": hid, "household_number": hh_num})

        def _handle_update_household(self, user: dict[str, Any], hh_id: int) -> None:
            b = self._read_json()
            with ctx.db.transaction() as conn:
                row = conn.execute("SELECT * FROM households WHERE id = ?", (hh_id,)).fetchone()
                if not row:
                    self._send_json(404, {"error": "Household not found."})
                    return
                ex = dict(row)
                if "head_inhabitant_id" in b:
                    head_id = None if b.get("head_inhabitant_id") in ("", None) else int(b["head_inhabitant_id"])
                else:
                    head_id = ex.get("head_inhabitant_id")
                conn.execute(
                    """
                    UPDATE households SET
                        purok_id=?, address=?, house_ownership=?, water_source=?, toilet_facility=?,
                        electricity=?, status=?, notes=?, household_name=?, household_type=?,
                        household_unit=?, monthly_income=?, head_inhabitant_id=?, updated_at=datetime('now')
                    WHERE id=?
                    """,
                    (
                        int(b.get("purok_id") or ex["purok_id"]),
                        str(b.get("address", ex["address"])).strip(),
                        str(b.get("house_ownership", ex["house_ownership"])),
                        str(b.get("water_source", ex["water_source"])),
                        str(b.get("toilet_facility", ex["toilet_facility"])),
                        (1 if b["electricity"] else 0) if "electricity" in b else ex["electricity"],
                        b.get("status") if b.get("status") in ("active", "vacant", "archived") else ex["status"],
                        str(b.get("notes", ex.get("notes", ""))).strip(),
                        str(b.get("household_name", ex.get("household_name", ""))).strip(),
                        str(b.get("household_type", ex.get("household_type", "Nuclear / Single Family"))).strip(),
                        str(b.get("household_unit", ex.get("household_unit", "Single House"))).strip(),
                        float(b["monthly_income"] or 0) if "monthly_income" in b else ex.get("monthly_income", 0),
                        head_id,
                        hh_id,
                    ),
                )
                if head_id:
                    conn.execute(
                        "UPDATE inhabitants SET household_id=?, residency_status=CASE WHEN residency_status='Unassigned' THEN 'Active' ELSE residency_status END, updated_at=datetime('now') WHERE id=?",
                        (hh_id, head_id),
                    )
                ctx.db.log_audit(user["id"], user["username"], "UPDATE_HOUSEHOLD", "Households", ex["household_number"], "Updated household", conn)
            ctx.hash_index.sync()
            self._send_json(200, {"ok": True})

        def _handle_list_families(self, query: dict[str, list[str]]) -> None:
            purok_id = _int_param(query, "purok_id")
            hh_id = _int_param(query, "household_id")
            q = _str_param(query, "q")
            clauses: list[str] = []
            params: list[Any] = []
            if purok_id > 0:
                clauses.append("h.purok_id = ?")
                params.append(purok_id)
            if hh_id > 0:
                clauses.append("f.household_id = ?")
                params.append(hh_id)
            if q:
                like = f"%{q}%"
                clauses.append("(f.family_code LIKE ? OR f.family_name LIKE ? OR h.household_number LIKE ? OR p.name LIKE ?)")
                params.extend([like] * 4)
            where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            with ctx.db.transaction() as conn:
                rows = conn.execute(
                    f"""
                    SELECT f.*, h.household_number, h.address AS household_address, h.purok_id, p.name AS purok_name,
                        (SELECT first_name || ' ' || last_name FROM inhabitants ih WHERE ih.id = f.head_inhabitant_id) AS head_name,
                        (SELECT COUNT(*) FROM inhabitants im WHERE im.family_id = f.id AND im.residency_status = 'Active') AS member_count
                    FROM families f
                    LEFT JOIN households h ON f.household_id = h.id
                    LEFT JOIN puroks p ON h.purok_id = p.id
                    {where_sql}
                    ORDER BY p.id ASC, h.household_number ASC, f.family_code ASC
                    """,
                    params,
                ).fetchall()
            self._send_json(200, {"families": [dict(r) for r in rows]})

        def _handle_get_family(self, fam_id: int) -> None:
            with ctx.db.transaction() as conn:
                fam = conn.execute(
                    """
                    SELECT f.*, h.household_number, h.address AS household_address, h.purok_id, p.name AS purok_name,
                        (SELECT first_name || ' ' || last_name FROM inhabitants ih WHERE ih.id = f.head_inhabitant_id) AS head_name
                    FROM families f LEFT JOIN households h ON f.household_id = h.id LEFT JOIN puroks p ON h.purok_id = p.id
                    WHERE f.id = ?
                    """,
                    (fam_id,),
                ).fetchone()
                if not fam:
                    self._send_json(404, {"error": "Family not found."})
                    return
                members = [
                    {**dict(r), "age": compute_age(r["birthdate"])}
                    for r in conn.execute(
                        "SELECT * FROM inhabitants WHERE family_id = ? ORDER BY CASE WHEN relationship_to_head = 'Head' THEN 0 ELSE 1 END, last_name ASC",
                        (fam_id,),
                    ).fetchall()
                ]
                fam_hh_id = fam["household_id"]
                assistance = [
                    dict(r)
                    for r in conn.execute(
                        """
                        SELECT
                            ar.*,
                            COALESCE(
                                NULLIF(TRIM(ar.beneficiary_scope), ''),
                                CASE
                                    WHEN ar.inhabitant_id IS NOT NULL THEN 'Resident'
                                    WHEN ar.family_id IS NOT NULL THEN 'Family'
                                    ELSE 'Household'
                                END
                            ) AS beneficiary_scope,
                            ap.title AS program_title,
                            ap.category AS program_category,
                            f.family_code,
                            f.family_name,
                            h.household_number,
                            CASE
                                WHEN COALESCE(
                                    NULLIF(TRIM(ar.beneficiary_scope), ''),
                                    CASE
                                        WHEN ar.inhabitant_id IS NOT NULL THEN 'Resident'
                                        WHEN ar.family_id IS NOT NULL THEN 'Family'
                                        ELSE 'Household'
                                    END
                                ) = 'Household' THEN COALESCE('Household ' || h.household_number, 'Entire Household')
                                WHEN COALESCE(
                                    NULLIF(TRIM(ar.beneficiary_scope), ''),
                                    CASE
                                        WHEN ar.inhabitant_id IS NOT NULL THEN 'Resident'
                                        WHEN ar.family_id IS NOT NULL THEN 'Family'
                                        ELSE 'Household'
                                    END
                                ) = 'Family' THEN COALESCE(f.family_name, 'This Family')
                                ELSE COALESCE(i.first_name || ' ' || i.last_name, 'Family Member')
                            END AS beneficiary_name
                        FROM assistance_records ar
                        JOIN assistance_programs ap ON ar.program_id = ap.id
                        LEFT JOIN inhabitants i ON ar.inhabitant_id = i.id
                        LEFT JOIN families f ON ar.family_id = f.id
                        LEFT JOIN households h ON ar.household_id = h.id
                        WHERE ar.family_id = ?
                           OR (
                               ? IS NOT NULL
                               AND ar.household_id = ?
                               AND COALESCE(
                                   NULLIF(TRIM(ar.beneficiary_scope), ''),
                                   CASE
                                       WHEN ar.inhabitant_id IS NOT NULL THEN 'Resident'
                                       WHEN ar.family_id IS NOT NULL THEN 'Family'
                                       ELSE 'Household'
                                   END
                               ) = 'Household'
                           )
                           OR (
                               i.family_id = ?
                               AND COALESCE(
                                   NULLIF(TRIM(ar.beneficiary_scope), ''),
                                   CASE
                                       WHEN ar.inhabitant_id IS NOT NULL THEN 'Resident'
                                       WHEN ar.family_id IS NOT NULL THEN 'Family'
                                       ELSE 'Household'
                                   END
                               ) = 'Resident'
                           )
                        ORDER BY ar.date_given DESC, ar.id DESC
                        """,
                        (fam_id, fam_hh_id, fam_hh_id, fam_id),
                    ).fetchall()
                ]
            self._send_json(200, {"family": dict(fam), "members": members, "assistance": assistance})

        def _handle_create_family(self, user: dict[str, Any]) -> None:
            b = self._read_json()
            name = str(b.get("family_name", "")).strip()
            if not name:
                self._send_json(400, {"error": "Family name is required."})
                return
            hh_id = int(b["household_id"]) if b.get("household_id") else None
            head_id = int(b["head_inhabitant_id"]) if b.get("head_inhabitant_id") else None
            with ctx.db.transaction() as conn:
                cnt = conn.execute("SELECT COUNT(*) FROM families").fetchone()[0] + 1
                code = str(b.get("family_code", "")).strip() or f"FAM-{cnt:03d}"
                cur = conn.execute(
                    "INSERT INTO families (family_code, household_id, head_inhabitant_id, family_name, monthly_income, status, notes) VALUES (?, ?, ?, ?, ?, 'active', ?)",
                    (code, hh_id, head_id, name, float(b.get("monthly_income") or 0), str(b.get("notes", "")).strip()),
                )
                fid = int(cur.lastrowid)
                if head_id:
                    conn.execute(
                        "UPDATE inhabitants SET family_id=?, household_id=COALESCE(?, household_id), relationship_to_head='Head', residency_status=CASE WHEN residency_status='Unassigned' THEN 'Active' ELSE residency_status END, updated_at=datetime('now') WHERE id=?",
                        (fid, hh_id, head_id),
                    )
                    if hh_id:
                        conn.execute(
                            "UPDATE households SET head_inhabitant_id=?, updated_at=datetime('now') WHERE id=? AND head_inhabitant_id IS NULL",
                            (head_id, hh_id),
                        )
                if hh_id:
                    fam_cnt = conn.execute("SELECT COUNT(*) FROM families WHERE household_id=? AND status='active'", (hh_id,)).fetchone()[0]
                    if fam_cnt > 1:
                        conn.execute(
                            "UPDATE households SET household_type='Extended / Multi-Family', updated_at=datetime('now') WHERE id=? AND household_type IN ('', 'Nuclear / Single Family', 'Single Person')",
                            (hh_id,),
                        )
                ctx.db.log_audit(user["id"], user["username"], "CREATE_FAMILY", "Families", code, f'Created "{name}"', conn)
            ctx.hash_index.sync()
            self._send_json(201, {"id": fid, "family_code": code})

        def _handle_update_family(self, user: dict[str, Any], fam_id: int) -> None:
            b = self._read_json()
            with ctx.db.transaction() as conn:
                row = conn.execute("SELECT * FROM families WHERE id = ?", (fam_id,)).fetchone()
                if not row:
                    self._send_json(404, {"error": "Family not found."})
                    return
                ex = dict(row)
                hh_id = None if b.get("household_id") in ("", None) and "household_id" in b else (int(b["household_id"]) if b.get("household_id") else ex["household_id"])
                head_id = None if b.get("head_inhabitant_id") in ("", None) and "head_inhabitant_id" in b else (int(b["head_inhabitant_id"]) if b.get("head_inhabitant_id") else ex["head_inhabitant_id"])
                conn.execute(
                    "UPDATE families SET family_name=?, household_id=?, head_inhabitant_id=?, monthly_income=?, status=?, notes=?, updated_at=datetime('now') WHERE id=?",
                    (
                        str(b.get("family_name", ex["family_name"])).strip(),
                        hh_id,
                        head_id,
                        float(b["monthly_income"]) if "monthly_income" in b else ex["monthly_income"],
                        b.get("status") if b.get("status") in ("active", "transferred", "dissolved") else ex["status"],
                        str(b.get("notes", ex.get("notes", ""))).strip(),
                        fam_id,
                    ),
                )
                if head_id:
                    conn.execute(
                        "UPDATE inhabitants SET family_id=?, household_id=COALESCE(?, household_id), relationship_to_head='Head', residency_status=CASE WHEN residency_status='Unassigned' THEN 'Active' ELSE residency_status END, updated_at=datetime('now') WHERE id=?",
                        (fam_id, hh_id, head_id),
                    )
                    if hh_id:
                        conn.execute(
                            "UPDATE households SET head_inhabitant_id=?, updated_at=datetime('now') WHERE id=? AND head_inhabitant_id IS NULL",
                            (head_id, hh_id),
                        )
                if hh_id:
                    fam_cnt = conn.execute("SELECT COUNT(*) FROM families WHERE household_id=? AND status='active'", (hh_id,)).fetchone()[0]
                    if fam_cnt > 1:
                        conn.execute(
                            "UPDATE households SET household_type='Extended / Multi-Family', updated_at=datetime('now') WHERE id=? AND household_type IN ('', 'Nuclear / Single Family', 'Single Person')",
                            (hh_id,),
                        )
            ctx.hash_index.sync()
            self._send_json(200, {"ok": True})

        def _handle_assign_family_member(self, user: dict[str, Any], fam_id: int) -> None:
            b = self._read_json()
            inh_id = int(b.get("inhabitant_id") or 0)
            rel = str(b.get("relationship_to_head", "Son")).strip()
            rel_cat = infer_relationship_category(rel, b.get("relationship_category"))
            with ctx.db.transaction() as conn:
                fam = conn.execute("SELECT * FROM families WHERE id = ?", (fam_id,)).fetchone()
                if not fam:
                    self._send_json(404, {"error": "Family not found."})
                    return
                conn.execute(
                    "UPDATE inhabitants SET family_id=?, household_id=?, relationship_to_head=?, relationship_category=?, residency_status=CASE WHEN residency_status='Unassigned' THEN 'Active' ELSE residency_status END, updated_at=datetime('now') WHERE id=?",
                    (fam_id, fam["household_id"], rel, rel_cat, inh_id),
                )
                if rel.lower() == "head":
                    conn.execute("UPDATE families SET head_inhabitant_id=?, updated_at=datetime('now') WHERE id=?", (inh_id, fam_id))
                    if fam["household_id"]:
                        conn.execute(
                            "UPDATE households SET head_inhabitant_id=?, updated_at=datetime('now') WHERE id=? AND head_inhabitant_id IS NULL",
                            (inh_id, fam["household_id"]),
                        )
                ctx.db.log_audit(user["id"], user["username"], "ASSIGN_MEMBER", "Families", fam["family_code"], f"Assigned #{inh_id} as {rel}", conn)
            ctx.hash_index.sync()
            self._send_json(200, {"ok": True})

        def _handle_unassign_family_member(self, user: dict[str, Any], fam_id: int, inh_id: int) -> None:
            with ctx.db.transaction() as conn:
                conn.execute(
                    "UPDATE inhabitants SET family_id=NULL, household_id=NULL, residency_status=CASE WHEN residency_status='Active' THEN 'Unassigned' ELSE residency_status END, updated_at=datetime('now') WHERE id=? AND family_id=?",
                    (inh_id, fam_id),
                )
                conn.execute("UPDATE families SET head_inhabitant_id=NULL WHERE id=? AND head_inhabitant_id=?", (fam_id, inh_id))
                conn.execute("UPDATE households SET head_inhabitant_id=NULL WHERE head_inhabitant_id=?", (inh_id,))
                ctx.db.log_audit(user["id"], user["username"], "UNASSIGN_MEMBER", "Families", fam_id, f"Unassigned #{inh_id}", conn)
            ctx.hash_index.sync()
            self._send_json(200, {"ok": True})

        def _handle_list_transfers(self) -> None:
            with ctx.db.transaction() as conn:
                rows = conn.execute(
                    """
                    SELECT t.*, fp.name AS from_purok_name, tp.name AS to_purok_name,
                           fh.household_number AS from_household_number, th.household_number AS to_household_number,
                           ff.family_name AS from_family_name, tf.family_name AS to_family_name,
                           u.username AS recorded_by_username
                    FROM transfers t
                    LEFT JOIN puroks fp ON t.from_purok_id = fp.id
                    LEFT JOIN puroks tp ON t.to_purok_id = tp.id
                    LEFT JOIN households fh ON t.from_household_id = fh.id
                    LEFT JOIN households th ON t.to_household_id = th.id
                    LEFT JOIN families ff ON t.from_family_id = ff.id
                    LEFT JOIN families tf ON t.to_family_id = tf.id
                    LEFT JOIN users u ON t.recorded_by = u.id
                    ORDER BY t.transfer_date DESC, t.id DESC
                    """
                ).fetchall()
            self._send_json(200, {"transfers": [dict(r) for r in rows]})

        def _handle_create_transfer(self, user: dict[str, Any]) -> None:
            from services.registry_service import RegistryService

            b = self._read_json()
            reg = RegistryService(ctx.db)
            try:
                rec = reg.record_transfer(
                    user,
                    transfer_type=str(b.get("transfer_type", "")),
                    subject_id=int(b.get("subject_id") or 0),
                    reason=str(b.get("reason", "")),
                    transfer_date=str(b.get("transfer_date") or datetime.date.today().isoformat()),
                    is_external=bool(b.get("is_external")),
                    to_household_id=int(b["to_household_id"]) if b.get("to_household_id") else None,
                    to_family_id=int(b["to_family_id"]) if b.get("to_family_id") else None,
                    to_purok_id=int(b["to_purok_id"]) if b.get("to_purok_id") else None,
                    destination_external=str(b.get("destination_external", "")),
                )
                ctx.hash_index.sync()
                self._send_json(201, {"id": rec["id"], "subjectName": rec["subject_name"]})
            except Exception as exc:
                self._send_json(400, {"error": str(exc)})

        def _handle_global_search(self, query: dict[str, list[str]]) -> None:
            q = _str_param(query, "q")[:80]
            limit = min(15, max(1, _int_param(query, "limit", 6)))
            if not q:
                self._send_json(200, {"query": "", "inhabitants": [], "households": [], "families": [], "total": 0})
                return
            ctx.hash_index.sync()
            like = f"%{q}%"
            num_id = int(q) if q.isdigit() else -1
            with ctx.db.transaction() as conn:
                inhabitants = [
                    {**dict(r), "age": compute_age(r["birthdate"])}
                    for r in conn.execute(
                        """
                        SELECT i.id, i.rbi_id, i.first_name, i.middle_name, i.last_name, i.suffix,
                               i.birthdate, i.sex, i.residency_status, h.household_number, p.name AS purok_name,
                               f.family_code, f.family_name
                        FROM inhabitants i
                        LEFT JOIN households h ON i.household_id = h.id
                        LEFT JOIN puroks p ON h.purok_id = p.id
                        LEFT JOIN families f ON i.family_id = f.id
                        WHERE i.id=? OR i.rbi_id LIKE ? OR i.first_name LIKE ? OR i.last_name LIKE ? OR i.middle_name LIKE ?
                           OR (i.first_name || ' ' || i.last_name) LIKE ? OR (i.last_name || ', ' || i.first_name) LIKE ?
                           OR h.household_number LIKE ? OR f.family_code LIKE ?
                        ORDER BY CASE WHEN i.id=? OR UPPER(i.rbi_id)=UPPER(?) THEN 0 ELSE 1 END, i.last_name ASC
                        LIMIT ?
                        """,
                        (num_id, like, like, like, like, like, like, like, like, num_id, q, limit),
                    ).fetchall()
                ]
                households = [
                    dict(r)
                    for r in conn.execute(
                        """
                        SELECT h.id, h.household_number, h.address, h.status, p.name AS purok_name,
                               (SELECT COUNT(*) FROM families f WHERE f.household_id = h.id) AS family_count,
                               (SELECT COUNT(*) FROM inhabitants i WHERE i.household_id = h.id AND i.residency_status = 'Active') AS member_count
                        FROM households h JOIN puroks p ON h.purok_id = p.id
                        WHERE h.id=? OR h.household_number LIKE ? OR h.address LIKE ? OR p.name LIKE ?
                        ORDER BY CASE WHEN h.id=? OR UPPER(h.household_number)=UPPER(?) THEN 0 ELSE 1 END, h.household_number ASC
                        LIMIT ?
                        """,
                        (num_id, like, like, like, num_id, q, limit),
                    ).fetchall()
                ]
                families = [
                    dict(r)
                    for r in conn.execute(
                        """
                        SELECT f.id, f.family_code, f.family_name, f.status, h.household_number, p.name AS purok_name,
                               (SELECT first_name || ' ' || last_name FROM inhabitants WHERE id = f.head_inhabitant_id) AS head_name,
                               (SELECT COUNT(*) FROM inhabitants i WHERE i.family_id = f.id AND i.residency_status = 'Active') AS member_count
                        FROM families f LEFT JOIN households h ON f.household_id = h.id LEFT JOIN puroks p ON h.purok_id = p.id
                        WHERE f.id=? OR f.family_code LIKE ? OR f.family_name LIKE ? OR h.household_number LIKE ? OR p.name LIKE ?
                        ORDER BY CASE WHEN f.id=? OR UPPER(f.family_code)=UPPER(?) THEN 0 ELSE 1 END, f.family_code ASC
                        LIMIT ?
                        """,
                        (num_id, like, like, like, like, num_id, q, limit),
                    ).fetchall()
                ]

            if ctx.hash_index.lookup_household(q):
                mode, key_type = "O(1) Hash Key Lookup", "household"
            elif ctx.hash_index.lookup_resident(q):
                mode, key_type = "O(1) Hash Key Lookup", "resident"
            else:
                mode, key_type = "O(n) Name / Text Scan", None

            self._send_json(200, {
                "query": q,
                "lookupMode": mode,
                "matchedKeyType": key_type,
                "inhabitants": inhabitants,
                "households": households,
                "families": families,
                "total": len(inhabitants) + len(households) + len(families),
            })

        def _handle_list_assistance(self, query: dict[str, list[str]]) -> None:
            pid = _int_param(query, "program_id")
            cat = _str_param(query, "relief_category")
            scope = _str_param(query, "beneficiary_scope")
            q = _str_param(query, "q")
            scope_sql = (
                "COALESCE(NULLIF(TRIM(ar.beneficiary_scope), ''), "
                "CASE WHEN ar.inhabitant_id IS NOT NULL THEN 'Resident' "
                "WHEN ar.family_id IS NOT NULL THEN 'Family' ELSE 'Household' END)"
            )
            clauses: list[str] = []
            params: list[Any] = []
            if pid > 0:
                clauses.append("ar.program_id = ?")
                params.append(pid)
            if cat in ("Regular Program", "Calamity-Related Relief"):
                clauses.append("ar.relief_category = ?")
                params.append(cat)
            if scope in ("Household", "Family", "Resident"):
                clauses.append(f"{scope_sql} = ?")
                params.append(scope)
            if q:
                like = f"%{q}%"
                clauses.append(
                    f"(ap.title LIKE ? OR i.first_name LIKE ? OR i.last_name LIKE ? OR f.family_name LIKE ? OR f.family_code LIKE ? OR COALESCE(h.household_number, hf.household_number, hi.household_number, '') LIKE ? OR ar.assistance_type LIKE ? OR ar.relief_category LIKE ? OR {scope_sql} LIKE ?)"
                )
                params.extend([like] * 9)
            where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            with ctx.db.transaction() as conn:
                rows = conn.execute(
                    f"""
                    SELECT ar.*,
                           {scope_sql} AS beneficiary_scope,
                           ap.title AS program_title, ap.category AS program_category, i.rbi_id,
                           CASE WHEN i.id IS NOT NULL THEN i.first_name || ' ' || i.last_name ELSE NULL END AS inhabitant_name,
                           f.family_code, f.family_name,
                           COALESCE(h.household_number, hf.household_number, hi.household_number) AS household_number
                    FROM assistance_records ar
                    JOIN assistance_programs ap ON ar.program_id = ap.id
                    LEFT JOIN inhabitants i ON ar.inhabitant_id = i.id
                    LEFT JOIN families f ON ar.family_id = f.id
                    LEFT JOIN households h ON ar.household_id = h.id
                    LEFT JOIN households hf ON f.household_id = hf.id
                    LEFT JOIN households hi ON i.household_id = hi.id
                    {where_sql}
                    ORDER BY ar.date_given DESC, ar.id DESC
                    """,
                    params,
                ).fetchall()
            self._send_json(200, {"records": [dict(r) for r in rows]})

        def _handle_create_assistance(self, user: dict[str, Any]) -> None:
            b = self._read_json()
            pid = int(b.get("program_id") or 0)
            raw_scope = str(b.get("beneficiary_scope") or "").strip()
            inh_id = int(b["inhabitant_id"]) if b.get("inhabitant_id") else None
            fam_id = int(b["family_id"]) if b.get("family_id") else None
            hh_id = int(b["household_id"]) if b.get("household_id") else None
            cat = "Calamity-Related Relief" if b.get("relief_category") == "Calamity-Related Relief" else "Regular Program"
            if not pid or not str(b.get("assistance_type", "")).strip() or not str(b.get("amount_or_value", "")).strip():
                self._send_json(400, {"error": "Program, assistance type, and amount/value are required."})
                return
            if raw_scope in ("Household", "Family", "Resident"):
                scope = raw_scope
                if scope == "Household":
                    if not hh_id:
                        self._send_json(400, {"error": "Select a beneficiary household for household-level assistance."})
                        return
                    inh_id = None
                    fam_id = None
                elif scope == "Family":
                    if not fam_id:
                        self._send_json(400, {"error": "Select a beneficiary family for family-level assistance."})
                        return
                    inh_id = None
                    hh_id = None
                else:
                    if not inh_id:
                        self._send_json(400, {"error": "Select a beneficiary resident for resident-level assistance."})
                        return
                    fam_id = None
                    hh_id = None
            else:
                if not any([inh_id, fam_id, hh_id]):
                    self._send_json(400, {"error": "Select a beneficiary resident, family, or household."})
                    return
                scope = "Resident" if inh_id else ("Family" if fam_id else "Household")
            with ctx.db.transaction() as conn:
                cur = conn.execute(
                    "INSERT INTO assistance_records (program_id, inhabitant_id, family_id, household_id, assistance_type, relief_category, beneficiary_scope, amount_or_value, date_given, remarks, recorded_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        pid, inh_id, fam_id, hh_id, str(b["assistance_type"]).strip(), cat, scope,
                        str(b["amount_or_value"]).strip(), str(b.get("date_given") or datetime.date.today().isoformat()),
                        str(b.get("remarks", "")).strip(), user["id"],
                    ),
                )
                aid = int(cur.lastrowid)
                ctx.db.log_audit(user["id"], user["username"], "RECORD_ASSISTANCE", "Community Assistance", aid, f"{b['assistance_type']} for {scope} ({cat})", conn)
            ctx.hash_index.sync()
            self._send_json(201, {"id": aid})

        def _handle_create_death(self, user: dict[str, Any]) -> None:
            b = self._read_json()
            is_res = 0 if b.get("is_resident") in (False, 0) else 1
            inh_id = int(b["inhabitant_id"]) if (is_res and b.get("inhabitant_id")) else None
            dod = str(b.get("date_of_death", "")).strip()
            pod = str(b.get("place_of_death", "")).strip()
            cod = str(b.get("cause_of_death", "")).strip()
            inf = str(b.get("informant_name", "")).strip()
            if not dod or not pod or not cod or not inf:
                self._send_json(400, {"error": "Date of death, place, cause, and informant name are required."})
                return
            with ctx.db.transaction() as conn:
                if is_res:
                    if not inh_id:
                        self._send_json(400, {"error": "Select a registered resident from the inhabitant list."})
                        return
                    r = conn.execute("SELECT * FROM inhabitants WHERE id = ?", (inh_id,)).fetchone()
                    if not r:
                        self._send_json(404, {"error": "Resident profile not found."})
                        return
                    name = f"{r['first_name']} {r['middle_name'] + ' ' if r['middle_name'] else ''}{r['last_name']}{' ' + r['suffix'] if r['suffix'] else ''}".strip()
                    sex = r["sex"]
                    dob = r["birthdate"]
                    age = compute_age(dob, dod)
                    conn.execute("UPDATE inhabitants SET residency_status='Deceased', updated_at=datetime('now') WHERE id=?", (inh_id,))
                else:
                    name = str(b.get("deceased_name", "")).strip()
                    if not name:
                        self._send_json(400, {"error": "Deceased full name is required for non-resident cases."})
                        return
                    sex = "Female" if b.get("sex") == "Female" else "Male"
                    dob = str(b.get("birthdate", "")).strip()
                    age = int(b.get("age_at_death") or (compute_age(dob, dod) if dob else 0))

                cur = conn.execute(
                    """
                    INSERT INTO death_registry (
                        inhabitant_id, is_resident, deceased_type, deceased_name, sex, birthdate, date_of_death,
                        age_at_death, place_of_death, cause_of_death, informant_name, informant_relation,
                        burial_permit_no, remarks, recorded_by
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        inh_id, is_res, str(b.get("deceased_type", "Physical")).strip(), name, sex, dob, dod,
                        age, pod, cod, inf, str(b.get("informant_relation", "")).strip(),
                        str(b.get("burial_permit_no", "")).strip(), str(b.get("remarks", "")).strip(), user["id"],
                    ),
                )
                did = int(cur.lastrowid)
                ctx.db.log_audit(user["id"], user["username"], "RECORD_DEATH", "Death Registry", did, f"Logged death: {name}", conn)
            ctx.hash_index.sync()
            self._send_json(201, {"id": did, "deceasedName": name})

        def _handle_report_form_a(self, hh_id: int) -> None:
            with ctx.db.transaction() as conn:
                profile = dict(conn.execute("SELECT * FROM barangay_profile WHERE id = 1").fetchone())
                hh = conn.execute("SELECT h.*, p.name AS purok_name, p.leader_name AS purok_leader FROM households h JOIN puroks p ON h.purok_id = p.id WHERE h.id = ?", (hh_id,)).fetchone()
                if not hh:
                    self._send_json(404, {"error": "Household not found."})
                    return
                families = [dict(r) for r in conn.execute("SELECT * FROM families WHERE household_id = ? ORDER BY family_code ASC, id ASC", (hh_id,)).fetchall()]
                members = [
                    {**dict(r), "age": compute_age(r["birthdate"])}
                    for r in conn.execute(
                        """
                        SELECT i.*, f.family_code, f.family_name
                        FROM inhabitants i LEFT JOIN families f ON i.family_id = f.id
                        WHERE i.household_id = ? AND i.residency_status = 'Active'
                        ORDER BY CASE WHEN i.family_id IS NULL THEN 1 ELSE 0 END, f.family_code ASC,
                                 CASE WHEN i.relationship_to_head = 'Head' THEN 0 ELSE 1 END, i.id ASC
                        """,
                        (hh_id,),
                    ).fetchall()
                ]
            groups: list[dict[str, Any]] = []
            seen: dict[str, int] = {}
            for m in members:
                key = str(m["family_id"]) if m["family_id"] else "unassigned"
                if key not in seen:
                    seen[key] = len(groups)
                    groups.append({
                        "family_id": m["family_id"],
                        "family_code": m.get("family_code") or "",
                        "family_name": m.get("family_name") or "Unassigned Family",
                        "members": [],
                    })
                groups[seen[key]]["members"].append(m)
            hh_dict = dict(hh)
            first_fam_head_id = next((f["head_inhabitant_id"] for f in families if f.get("head_inhabitant_id")), None)
            target_head_id = hh_dict.get("head_inhabitant_id") or first_fam_head_id
            head = (
                next((m for m in members if m["id"] == target_head_id), None)
                if target_head_id
                else None
            ) or next((m for m in members if str(m.get("relationship_to_head", "")).lower() == "head"), members[0] if members else None)
            self._send_json(200, {
                "profile": profile,
                "household": hh_dict,
                "families": families,
                "familyGroups": groups,
                "members": members,
                "headMember": head,
                "generatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            })

        def _handle_report_form_b(self, inh_id: int) -> None:
            with ctx.db.transaction() as conn:
                profile = dict(conn.execute("SELECT * FROM barangay_profile WHERE id = 1").fetchone())
                row = conn.execute(
                    """
                    SELECT i.*, h.household_number, h.address AS household_address, p.name AS purok_name, f.family_code, f.family_name
                    FROM inhabitants i
                    LEFT JOIN households h ON i.household_id = h.id
                    LEFT JOIN puroks p ON h.purok_id = p.id
                    LEFT JOIN families f ON i.family_id = f.id
                    WHERE i.id = ?
                    """,
                    (inh_id,),
                ).fetchone()
                if not row:
                    self._send_json(404, {"error": "Inhabitant not found."})
                    return
            self._send_json(200, {
                "profile": profile,
                "inhabitant": {**dict(row), "age": compute_age(row["birthdate"])},
                "generatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            })

        def _handle_report_form_c(self) -> None:
            with ctx.db.transaction() as conn:
                profile = dict(conn.execute("SELECT * FROM barangay_profile WHERE id = 1").fetchone())
                active = [dict(r) for r in conn.execute("SELECT * FROM inhabitants WHERE residency_status = 'Active'").fetchall()]
                total_hh = conn.execute("SELECT COUNT(*) FROM households WHERE status = 'active'").fetchone()[0]
                total_fam = conn.execute("SELECT COUNT(*) FROM families WHERE status = 'active'").fetchone()[0]
                puroks = [dict(r) for r in conn.execute("SELECT * FROM puroks ORDER BY name COLLATE NOCASE ASC").fetchall()]

                brackets = [{"label": lbl, "male": 0, "female": 0, "total": 0, "remarks": ""} for lbl, _, _ in AGE_BRACKET_DEFS]
                def mk() -> dict[str, int]:
                    return {"male": 0, "female": 0, "total": 0}
                def bump(b: dict[str, int], sx: str) -> None:
                    b["male" if sx == "Male" else "female"] += 1
                    b["total"] += 1

                sec = {k: mk() for k in ("laborForce", "unemployed", "osc", "osy", "pwd", "ofw", "soloParent", "ip")}
                civ = {"single": mk(), "married": mk()}
                cit = {"filipino": mk(), "foreigner": mk()}

                for m in active:
                    age = compute_age(m["birthdate"])
                    sx = "Female" if m["sex"] == "Female" else "Male"
                    for idx, (_, mn, mx) in enumerate(AGE_BRACKET_DEFS):
                        if age >= mn and (mx is None or age <= mx):
                            bump(brackets[idx], sx)
                            break
                    emp = str(m.get("employment_status") or "").lower()
                    occ = str(m.get("occupation") or "").lower()
                    is_unemp = emp == "unemployed" or occ == "unemployed"
                    is_emp = emp in ("labor/employed", "employed") or (not emp and age >= 15 and bool(occ) and occ not in {"student", "housewife", "unemployed", "retired", "none", "n/a"})
                    if is_unemp:
                        bump(sec["unemployed"], sx)
                        bump(sec["laborForce"], sx)
                    elif is_emp:
                        bump(sec["laborForce"], sx)
                    if m.get("is_osc") and 6 <= age <= 14:
                        bump(sec["osc"], sx)
                    if m.get("is_osy") and 15 <= age <= 24:
                        bump(sec["osy"], sx)
                    if m.get("is_pwd"):
                        bump(sec["pwd"], sx)
                    if m.get("is_ofw"):
                        bump(sec["ofw"], sx)
                    if m.get("is_solo_parent"):
                        bump(sec["soloParent"], sx)
                    if m.get("is_ip") or bool(str(m.get("ethnicity") or "").strip()):
                        bump(sec["ip"], sx)
                    cs = str(m.get("civil_status") or "").lower()
                    if cs == "single":
                        bump(civ["single"], sx)
                    elif cs == "married" and age >= 18:
                        bump(civ["married"], sx)
                    cz = str(m.get("citizenship") or "Filipino").lower()
                    bump(cit["foreigner" if "foreign" in cz else "filipino"], sx)

                purok_rows = []
                for p in puroks:
                    mems = conn.execute(
                        "SELECT i.sex, i.birthdate, i.voter_status, i.is_senior, i.is_pwd, i.is_4ps FROM inhabitants i JOIN households h ON i.household_id = h.id WHERE h.purok_id = ? AND i.residency_status = 'Active'",
                        (p["id"],),
                    ).fetchall()
                    p_hh = conn.execute("SELECT COUNT(*) FROM households WHERE purok_id = ? AND status = 'active'", (p["id"],)).fetchone()[0]
                    p_fam = conn.execute("SELECT COUNT(*) FROM families f JOIN households h ON f.household_id = h.id WHERE h.purok_id = ? AND f.status = 'active'", (p["id"],)).fetchone()[0]
                    purok_rows.append({
                        "purok_id": p["id"],
                        "purok_name": p["name"],
                        "leader_name": p["leader_name"],
                        "households": p_hh,
                        "families": p_fam,
                        "total_population": len(mems),
                        "male": sum(1 for x in mems if x["sex"] == "Male"),
                        "female": sum(1 for x in mems if x["sex"] != "Male"),
                        "minors": sum(1 for x in mems if compute_age(x["birthdate"]) < 18),
                        "seniors": sum(1 for x in mems if x["is_senior"] or compute_age(x["birthdate"]) >= 60),
                        "voters": sum(1 for x in mems if x["voter_status"] == "Registered"),
                        "pwds": sum(1 for x in mems if x["is_pwd"]),
                        "fourPs": sum(1 for x in mems if x["is_4ps"]),
                    })

            self._send_json(200, {
                "profile": profile,
                "ageBrackets": brackets,
                "sectors": [
                    {"label": "Labor Force", **sec["laborForce"], "remarks": "Total Number of Employed and Unemployed"},
                    {"label": "Unemployed", **sec["unemployed"], "remarks": ""},
                    {"label": "Out of School Children (OSC) (6-14 years old)", **sec["osc"], "remarks": ""},
                    {"label": "Out of School Youth (OSY) (15-24 years old)", **sec["osy"], "remarks": ""},
                    {"label": "Person with Disabilities (PWDs)", **sec["pwd"], "remarks": ""},
                    {"label": "Overseas Filipino Workers (OFWs)", **sec["ofw"], "remarks": ""},
                    {"label": "Solo Parents", **sec["soloParent"], "remarks": ""},
                    {"label": "Indigenous Peoples (IPs)", **sec["ip"], "remarks": "No Indigenous People in the Barangay" if sec["ip"]["total"] == 0 else ""},
                ],
                "civilStatus": [
                    {"label": "Single", **civ["single"], "remarks": "Number of Single Age 0 years old and above"},
                    {"label": "Married", **civ["married"], "remarks": "Number of Married Age 18 years old and above"},
                ],
                "citizenship": [
                    {"label": "Filipino", **cit["filipino"], "remarks": ""},
                    {"label": "Foreigner", **cit["foreigner"], "remarks": ""},
                ],
                "rows": purok_rows,
                "totals": {
                    "households": total_hh,
                    "families": total_fam,
                    "total_population": len(active),
                    "male": sum(1 for m in active if m["sex"] == "Male"),
                    "female": sum(1 for m in active if m["sex"] != "Male"),
                    "minors": sum(r["minors"] for r in purok_rows),
                    "seniors": sum(r["seniors"] for r in purok_rows),
                    "voters": sum(r["voters"] for r in purok_rows),
                    "pwds": sec["pwd"]["total"],
                    "fourPs": sum(r["fourPs"] for r in purok_rows),
                },
                "generatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            })

        def _handle_official_lists(self, user: dict[str, Any], query: dict[str, list[str]]) -> None:
            purok_id = _int_param(query, "purok_id")
            youth_max = 24 if _int_param(query, "youth_max_age", 30) == 24 else 30
            assist_prog_id = _int_param(query, "program_id")
            assist_type = _str_param(query, "assistance_type")
            assist_cat = _str_param(query, "relief_category")
            vax_filter = _str_param(query, "vaccine")
            can_view_vax = user.get("role") in ("admin", "health_officer")
            with ctx.db.transaction() as conn:
                profile = dict(conn.execute("SELECT * FROM barangay_profile WHERE id = 1").fetchone())
                puroks = [dict(r) for r in conn.execute("SELECT id, name FROM puroks ORDER BY name COLLATE NOCASE ASC").fetchall()]
                p_clause = "AND h.purok_id = ?" if purok_id > 0 else ""
                p_params = [purok_id] if purok_id > 0 else []
                all_active = [
                    {**dict(r), "age": compute_age(r["birthdate"])}
                    for r in conn.execute(
                        f"""
                        SELECT i.*, h.household_number, h.address AS household_address, h.purok_id,
                               COALESCE(p.name, 'Unassigned') AS purok_name, f.family_code, f.family_name
                        FROM inhabitants i
                        LEFT JOIN households h ON i.household_id = h.id
                        LEFT JOIN puroks p ON h.purok_id = p.id
                        LEFT JOIN families f ON i.family_id = f.id
                        WHERE i.residency_status = 'Active' {p_clause}
                        ORDER BY COALESCE(p.name, 'ZZZ') ASC, i.last_name ASC, i.first_name ASC
                        """,
                        p_params,
                    ).fetchall()
                ]
                active_families = [
                    dict(r)
                    for r in conn.execute(
                        f"""
                        SELECT f.*, h.household_number, h.purok_id, COALESCE(p.name, 'Unassigned') AS purok_name
                        FROM families f LEFT JOIN households h ON f.household_id = h.id LEFT JOIN puroks p ON h.purok_id = p.id
                        WHERE f.status = 'active' {p_clause}
                        ORDER BY COALESCE(p.name, 'ZZZ') ASC, f.family_name ASC, f.id ASC
                        """,
                        p_params,
                    ).fetchall()
                ]
                active_households = [
                    dict(r)
                    for r in conn.execute(
                        f"""
                        SELECT h.*, p.name AS purok_name,
                            (SELECT COUNT(*) FROM families f WHERE f.household_id = h.id AND f.status = 'active') AS family_count
                        FROM households h JOIN puroks p ON h.purok_id = p.id
                        WHERE h.status = 'active' {p_clause}
                        ORDER BY p.name ASC, h.household_number ASC
                        """,
                        p_params,
                    ).fetchall()
                ]

            brgy_short = re.sub(r"^barangay\s+", "", str(profile.get("barangay_name", "BAYAN")), flags=re.I).strip().upper()
            seniors = [
                {
                    "id": r["id"], "rbi_id": r["rbi_id"], "complete_name": _format_complete_name(r),
                    "birthdate": r["birthdate"], "age": r["age"], "sex": "F" if r["sex"] == "Female" else "M",
                    "civil_status": str(r.get("civil_status", "")).upper(), "purok_name": str(r.get("purok_name", "")).upper(),
                }
                for r in all_active
                if r["age"] >= 60 or r["is_senior"] == 1
            ]
            youths = [
                {
                    "id": r["id"], "rbi_id": r["rbi_id"], "complete_name": _format_complete_name(r),
                    "birthdate": r["birthdate"], "age": r["age"], "sex": "F" if r["sex"] == "Female" else "M",
                    "civil_status": str(r.get("civil_status", "")).upper(),
                    "educational_attainment": r.get("educational_attainment") or "—",
                    "classification": "OSY" if r.get("is_osy") else ("SK Voter" if r.get("voter_status") == "SK Voter" else (r.get("occupation") or "In-School / Youth")),
                    "purok_name": str(r.get("purok_name", "")).upper(),
                }
                for r in all_active
                if 15 <= r["age"] <= youth_max
            ]
            by_fam: dict[int, list[dict[str, Any]]] = {}
            by_hh: dict[int, list[dict[str, Any]]] = {}
            for r in all_active:
                if r.get("family_id"):
                    by_fam.setdefault(r["family_id"], []).append(r)
                if r.get("household_id"):
                    by_hh.setdefault(r["household_id"], []).append(r)

            family_heads = []
            for f in active_families:
                fm = by_fam.get(f["id"], [])
                head = next((m for m in fm if f.get("head_inhabitant_id") and m["id"] == f["head_inhabitant_id"]), None)
                if not head:
                    head = next((m for m in fm if str(m.get("relationship_to_head", "")).lower() == "head"), fm[0] if fm else None)
                spouse = next((m for m in fm if (not head or m["id"] != head["id"]) and str(m.get("relationship_to_head", "")).strip().lower() in ("spouse", "live-in partner", "partner")), None)
                family_heads.append({
                    "id": f["id"],
                    "family_code": f["family_code"],
                    "head_name": _format_complete_name(head) if head else str(f["family_name"]).upper(),
                    "spouse_or_remarks": _format_complete_name(spouse) if spouse else "Deceased/Solo Parent/One-person Household",
                    "has_spouse": bool(spouse),
                    "composition": _classify_members(fm),
                    "member_count": len(fm),
                    "purok_name": str(f["purok_name"]).upper(),
                    "barangay": brgy_short,
                })
            family_heads.sort(key=lambda x: (x["purok_name"], x["head_name"]))

            hh_list = []
            for h in active_households:
                hm = by_hh.get(h["id"], [])
                first_fam = next((f for f in active_families if f.get("household_id") == h["id"] and f.get("head_inhabitant_id")), None)
                target_head_id = h.get("head_inhabitant_id") or (first_fam["head_inhabitant_id"] if first_fam else None)
                phead = (
                    next((m for m in hm if m["id"] == target_head_id), None)
                    if target_head_id
                    else None
                ) or next((m for m in hm if str(m.get("relationship_to_head", "")).lower() == "head"), hm[0] if hm else None)
                hh_list.append({
                    "id": h["id"],
                    "household_number": h["household_number"],
                    "household_name": h.get("household_name") or (_format_complete_name(phead) if phead else "—"),
                    "head_name": _format_complete_name(phead) if phead else "UNASSIGNED",
                    "address": h.get("address") or "",
                    "household_type": h.get("household_type") or "Nuclear / Single Family",
                    "house_ownership": h.get("house_ownership") or "Owned",
                    "composition": _classify_members(hm),
                    "family_count": h.get("family_count", 0),
                    "member_count": len(hm),
                    "purok_name": str(h["purok_name"]).upper(),
                    "barangay": brgy_short,
                })

            with ctx.db.transaction() as conn:
                assist_programs = [dict(r) for r in conn.execute("SELECT id, title, category FROM assistance_programs ORDER BY title ASC").fetchall()]
                assist_types = [
                    r["assistance_type"]
                    for r in conn.execute(
                        "SELECT DISTINCT assistance_type FROM assistance_records WHERE TRIM(COALESCE(assistance_type, '')) != '' ORDER BY assistance_type ASC"
                    ).fetchall()
                ]
                a_clauses: list[str] = []
                a_params: list[Any] = []
                if purok_id > 0:
                    a_clauses.append("h.purok_id = ?")
                    a_params.append(purok_id)
                if assist_prog_id > 0:
                    a_clauses.append("ar.program_id = ?")
                    a_params.append(assist_prog_id)
                if assist_type:
                    a_clauses.append("LOWER(ar.assistance_type) = LOWER(?)")
                    a_params.append(assist_type)
                if assist_cat in ("Regular Program", "Calamity-Related Relief"):
                    a_clauses.append("ar.relief_category = ?")
                    a_params.append(assist_cat)
                a_where = f"WHERE {' AND '.join(a_clauses)}" if a_clauses else ""
                a_rows = [
                    dict(r)
                    for r in conn.execute(
                        f"""
                        SELECT ar.id, ar.program_id, ar.assistance_type, ar.relief_category, ar.amount_or_value, ar.date_given, ar.remarks,
                               ap.title AS program_title,
                               i.id AS resident_id, i.last_name, i.first_name, i.middle_name, i.suffix,
                               f.family_code, f.family_name,
                               h.household_number, h.household_name,
                               COALESCE(p.name, 'Unassigned') AS purok_name
                        FROM assistance_records ar
                        JOIN assistance_programs ap ON ar.program_id = ap.id
                        LEFT JOIN inhabitants i ON ar.inhabitant_id = i.id
                        LEFT JOIN families f ON ar.family_id = f.id
                        LEFT JOIN households h ON COALESCE(ar.household_id, i.household_id, f.household_id) = h.id
                        LEFT JOIN puroks p ON h.purok_id = p.id
                        {a_where}
                        ORDER BY COALESCE(p.name, 'ZZZ') ASC, ar.date_given DESC, ar.id DESC
                        """,
                        a_params,
                    ).fetchall()
                ]

                vax_options: list[str] = []
                vax_rows: list[dict[str, Any]] = []
                if can_view_vax:
                    vax_options = [
                        r["vaccine_name"]
                        for r in conn.execute(
                            "SELECT DISTINCT vaccine_name FROM vaccination_records WHERE TRIM(COALESCE(vaccine_name, '')) != '' ORDER BY vaccine_name ASC"
                        ).fetchall()
                    ]
                    v_clauses: list[str] = []
                    v_params: list[Any] = []
                    if purok_id > 0:
                        v_clauses.append("h.purok_id = ?")
                        v_params.append(purok_id)
                    if vax_filter:
                        if vax_filter.upper() == "COVID-19":
                            v_clauses.append("LOWER(v.vaccine_name) LIKE '%covid%'")
                        else:
                            v_clauses.append("LOWER(v.vaccine_name) = LOWER(?)")
                            v_params.append(vax_filter)
                    v_where = f"WHERE {' AND '.join(v_clauses)}" if v_clauses else ""
                    vax_rows = [
                        dict(r)
                        for r in conn.execute(
                            f"""
                            SELECT v.id, v.vaccine_name, v.dose_number, v.date_administered, v.next_due_date, v.facility, v.administered_by,
                                   i.rbi_id, i.last_name, i.first_name, i.middle_name, i.suffix, i.birthdate, i.sex,
                                   COALESCE(p.name, 'Unassigned') AS purok_name
                            FROM vaccination_records v
                            JOIN inhabitants i ON v.inhabitant_id = i.id
                            LEFT JOIN households h ON i.household_id = h.id
                            LEFT JOIN puroks p ON h.purok_id = p.id
                            {v_where}
                            ORDER BY COALESCE(p.name, 'ZZZ') ASC, i.last_name ASC, i.first_name ASC, v.date_administered DESC
                            """,
                            v_params,
                        ).fetchall()
                    ]

            assist_beneficiaries = []
            for r in a_rows:
                if r.get("resident_id"):
                    b_name = _format_complete_name(r)
                    b_scope = "Resident"
                elif r.get("family_name"):
                    fcode = f" ({r['family_code']})" if r.get("family_code") else ""
                    b_name = f"{str(r['family_name']).upper()}{fcode}"
                    b_scope = "Family"
                elif r.get("household_number"):
                    b_name = f"{str(r['household_name']).upper()} ({r['household_number']})" if r.get("household_name") else f"HOUSEHOLD {str(r['household_number']).upper()}"
                    b_scope = "Household"
                else:
                    b_name = "UNSPECIFIED BENEFICIARY"
                    b_scope = "Household"
                assist_beneficiaries.append({
                    "id": r["id"],
                    "beneficiary_name": b_name,
                    "beneficiary_scope": b_scope,
                    "program_id": r["program_id"],
                    "program_title": r.get("program_title") or "",
                    "assistance_type": r.get("assistance_type") or "",
                    "relief_category": r.get("relief_category") or "Regular Program",
                    "amount_or_value": r.get("amount_or_value") or "",
                    "date_given": r.get("date_given") or "",
                    "purok_name": str(r.get("purok_name") or "").upper(),
                    "barangay": brgy_short,
                })

            vaccinated_list = (
                [
                    {
                        "id": r["id"],
                        "rbi_id": r["rbi_id"],
                        "complete_name": _format_complete_name(r),
                        "age": compute_age(r["birthdate"]),
                        "sex": "F" if r["sex"] == "Female" else "M",
                        "vaccine_name": r.get("vaccine_name") or "",
                        "dose_number": r.get("dose_number") or "",
                        "date_administered": r.get("date_administered") or "",
                        "next_due_date": r.get("next_due_date") or "",
                        "facility": r.get("facility") or "",
                        "administered_by": r.get("administered_by") or "",
                        "purok_name": str(r.get("purok_name") or "").upper(),
                        "barangay": brgy_short,
                    }
                    for r in vax_rows
                ]
                if can_view_vax
                else None
            )

            self._send_json(200, {
                "profile": profile,
                "puroks": puroks,
                "seniorCitizens": seniors,
                "familyHeads": family_heads,
                "householdsList": hh_list,
                "youths": youths,
                "youthMaxAge": youth_max,
                "assistanceBeneficiaries": assist_beneficiaries,
                "assistancePrograms": assist_programs,
                "assistanceTypes": assist_types,
                "canViewVaccinations": can_view_vax,
                "vaccinatedResidents": vaccinated_list,
                "vaccineOptions": vax_options,
                "generatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            })

        def _handle_export(self, user: dict[str, Any], entity: str, query: dict[str, list[str]], preview: bool) -> None:
            if entity == "vaccinations" and user.get("role") not in ("admin", "health_officer"):
                self._send_json(403, {"error": "Restricted: only Administrators and Health Officers may access vaccination exports."})
                return
            q = _str_param(query, "q")
            like = f"%{q}%"
            purok_id = _int_param(query, "purok_id")
            hh_id = _int_param(query, "household_id")
            fam_id = _int_param(query, "family_id")
            sex = _str_param(query, "sex")
            status = _str_param(query, "status")
            sector = _str_param(query, "sector")

            with ctx.db.transaction() as conn:
                if entity == "inhabitants":
                    clauses, params = [], []
                    if q:
                        clauses.append("(i.rbi_id LIKE ? OR i.last_name LIKE ? OR i.first_name LIKE ? OR h.household_number LIKE ?)")
                        params.extend([like] * 4)
                    if purok_id > 0:
                        clauses.append("h.purok_id = ?")
                        params.append(purok_id)
                    if hh_id > 0:
                        clauses.append("i.household_id = ?")
                        params.append(hh_id)
                    if fam_id > 0:
                        clauses.append("i.family_id = ?")
                        params.append(fam_id)
                    if sex in ("Male", "Female"):
                        clauses.append("i.sex = ?")
                        params.append(sex)
                    if status in ("Active", "Transferred Out", "Unassigned", "Deceased"):
                        clauses.append("i.residency_status = ?")
                        params.append(status)
                    smap = {"senior": "i.is_senior=1", "pwd": "i.is_pwd=1", "solo_parent": "i.is_solo_parent=1", "4ps": "i.is_4ps=1", "voter": "i.voter_status='Registered'", "ofw": "i.is_ofw=1"}
                    if sector in smap:
                        clauses.append(smap[sector])
                    ws = f"WHERE {' AND '.join(clauses)}" if clauses else ""
                    headers = ["rbi_id", "last_name", "first_name", "middle_name", "suffix", "birthdate", "sex", "civil_status", "citizenship", "occupation", "educational_attainment", "contact_number", "voter_status", "household_number", "family_code", "purok_name", "residency_status"]
                    rows = [dict(r) for r in conn.execute(f"SELECT i.*, h.household_number, f.family_code, p.name AS purok_name FROM inhabitants i LEFT JOIN households h ON i.household_id=h.id LEFT JOIN families f ON i.family_id=f.id LEFT JOIN puroks p ON h.purok_id=p.id {ws} ORDER BY i.rbi_id ASC", params).fetchall()]
                elif entity == "households":
                    clauses, params = [], []
                    if q:
                        clauses.append("(h.household_number LIKE ? OR h.address LIKE ? OR p.name LIKE ?)")
                        params.extend([like] * 3)
                    if purok_id > 0:
                        clauses.append("h.purok_id = ?")
                        params.append(purok_id)
                    if status in ("active", "vacant", "archived"):
                        clauses.append("h.status = ?")
                        params.append(status)
                    ws = f"WHERE {' AND '.join(clauses)}" if clauses else ""
                    headers = ["household_number", "purok_name", "address", "house_ownership", "water_source", "toilet_facility", "status"]
                    rows = [dict(r) for r in conn.execute(f"SELECT h.*, p.name AS purok_name FROM households h JOIN puroks p ON h.purok_id=p.id {ws} ORDER BY h.household_number ASC", params).fetchall()]
                elif entity == "families":
                    clauses, params = [], []
                    if q:
                        clauses.append("(f.family_code LIKE ? OR f.family_name LIKE ? OR h.household_number LIKE ?)")
                        params.extend([like] * 3)
                    if purok_id > 0:
                        clauses.append("h.purok_id = ?")
                        params.append(purok_id)
                    ws = f"WHERE {' AND '.join(clauses)}" if clauses else ""
                    headers = ["family_code", "family_name", "purok_name", "household_number", "monthly_income", "status"]
                    rows = [dict(r) for r in conn.execute(f"SELECT f.*, h.household_number, p.name AS purok_name FROM families f LEFT JOIN households h ON f.household_id=h.id LEFT JOIN puroks p ON h.purok_id=p.id {ws} ORDER BY f.family_code ASC", params).fetchall()]
                elif entity == "assistance":
                    headers = ["date_given", "program_title", "relief_category", "assistance_type", "amount_or_value", "beneficiary_name", "purok_name", "household_number", "remarks"]
                    rows = [dict(r) for r in conn.execute("SELECT ar.date_given, ap.title AS program_title, ar.relief_category, ar.assistance_type, ar.amount_or_value, COALESCE(i.first_name || ' ' || i.last_name, f.family_name, 'Household') AS beneficiary_name, p.name AS purok_name, h.household_number, ar.remarks FROM assistance_records ar JOIN assistance_programs ap ON ar.program_id=ap.id LEFT JOIN inhabitants i ON ar.inhabitant_id=i.id LEFT JOIN families f ON ar.family_id=f.id LEFT JOIN households h ON COALESCE(ar.household_id, i.household_id, f.household_id)=h.id LEFT JOIN puroks p ON h.purok_id=p.id ORDER BY ar.date_given DESC").fetchall()]
                elif entity == "vaccinations":
                    headers = ["rbi_id", "inhabitant_name", "purok_name", "vaccine_name", "dose_number", "date_administered", "next_due_date", "administered_by", "facility", "lot_number", "adverse_reaction"]
                    rows = [dict(r) for r in conn.execute("SELECT i.rbi_id, i.first_name || ' ' || i.last_name AS inhabitant_name, p.name AS purok_name, v.vaccine_name, v.dose_number, v.date_administered, v.next_due_date, v.administered_by, v.facility, v.lot_number, v.adverse_reaction FROM vaccination_records v JOIN inhabitants i ON v.inhabitant_id=i.id LEFT JOIN households h ON i.household_id=h.id LEFT JOIN puroks p ON h.purok_id=p.id ORDER BY v.date_administered DESC").fetchall()]
                elif entity == "deaths":
                    headers = ["deceased_name", "is_resident", "sex", "birthdate", "date_of_death", "age_at_death", "place_of_death", "cause_of_death", "informant_name", "burial_permit_no"]
                    rows = [dict(r) for r in conn.execute("SELECT d.* FROM death_registry d ORDER BY d.date_of_death DESC").fetchall()]
                else:
                    self._send_json(400, {"error": "Unsupported export entity."})
                    return

            if preview:
                self._send_json(200, {"entity": entity, "headers": headers, "totalCount": len(rows), "rows": rows[:150]})
            else:
                ctx.db.log_audit(user["id"], user["username"], "EXPORT_CSV", "Import & Export", entity, f"Exported {len(rows)} rows")
                self._send_bytes(200, "text/csv; charset=utf-8", _to_csv(rows, headers).encode("utf-8"), f"rbi_{entity}_{datetime.date.today().isoformat()}.csv")

        def _handle_xlsx_to_csv(self) -> None:
            b = self._read_json()
            raw_b64 = str(b.get("xlsxBase64", "")).strip()
            if not raw_b64:
                self._send_json(400, {"error": "Excel file payload is empty."})
                return
            try:
                raw_bytes = base64.b64decode(raw_b64)
                with zipfile.ZipFile(io.BytesIO(raw_bytes), "r") as zf:
                    names = zf.namelist()
                    shared: list[str] = []
                    if "xl/sharedStrings.xml" in names:
                        root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
                        for si in root.iter():
                            if si.tag.endswith("}si") or si.tag == "si":
                                parts = [t.text or "" for t in si.iter() if t.tag.endswith("}t") or t.tag == "t"]
                                shared.append("".join(parts))
                    sheets = sorted(n for n in names if re.match(r"^xl/worksheets/sheet\d+\.xml$", n, re.I))
                    if not sheets:
                        self._send_json(400, {"error": "No worksheet found inside the Excel file."})
                        return
                    sroot = ET.fromstring(zf.read(sheets[0]))

                    def _col_idx(ref: str) -> int:
                        m = re.match(r"^([A-Za-z]+)", ref)
                        if not m:
                            return 0
                        n = 0
                        for ch in m.group(1).upper():
                            n = n * 26 + (ord(ch) - 64)
                        return n - 1

                    rows: list[list[str]] = []
                    for elem in sroot.iter():
                        if not (elem.tag.endswith("}row") or elem.tag == "row"):
                            continue
                        cells: list[str] = []
                        for c in elem:
                            if not (c.tag.endswith("}c") or c.tag == "c"):
                                continue
                            ref = c.attrib.get("r", "")
                            ci = _col_idx(ref) if ref else len(cells)
                            ctype = c.attrib.get("t", "")
                            val = ""
                            if ctype == "s":
                                vnode = next((ch for ch in c if ch.tag.endswith("}v") or ch.tag == "v"), None)
                                if vnode is not None and (vnode.text or "").isdigit():
                                    si_idx = int(vnode.text or "0")
                                    val = shared[si_idx] if 0 <= si_idx < len(shared) else ""
                            elif ctype == "inlineStr":
                                val = "".join(t.text or "" for t in c.iter() if t.tag.endswith("}t") or t.tag == "t")
                            else:
                                vnode = next((ch for ch in c if ch.tag.endswith("}v") or ch.tag == "v"), None)
                                val = (vnode.text or "") if vnode is not None else ""
                            while len(cells) <= ci:
                                cells.append("")
                            cells[ci] = val.strip()
                        if any(x != "" for x in cells):
                            rows.append(cells)
                max_cols = max((len(r) for r in rows), default=0)
                buf = io.StringIO()
                writer = csv.writer(buf)
                for r in rows:
                    writer.writerow([r[i] if i < len(r) else "" for i in range(max_cols)])
                self._send_json(200, {"csv": buf.getvalue().strip()})
            except Exception as exc:
                self._send_json(400, {"error": f"Unable to parse Excel file: {exc}"})

        def _handle_import_inhabitants(self, user: dict[str, Any]) -> None:
            b = self._read_json()
            csv_text = str(b.get("csv", "")).lstrip("\ufeff").strip()
            if not csv_text:
                self._send_json(400, {"error": "CSV content is empty."})
                return
            first_line = csv_text.splitlines()[0] if csv_text.splitlines() else ""
            delimiter = "\t" if ("\t" in first_line and "," not in first_line) else ","
            reader = csv.DictReader(io.StringIO(csv_text), delimiter=delimiter)
            if not reader.fieldnames:
                self._send_json(400, {"error": "CSV header row is missing."})
                return

            def _norm_h(h: str) -> str:
                s = re.sub(r"[()/]+", " ", h.lstrip("\ufeff").strip().lower())
                return re.sub(r"\s+", "_", s).strip("_")

            def _norm_date(raw: str) -> str:
                s = raw.strip()
                if not s:
                    return ""
                if re.match(r"^\d{4}-\d{2}-\d{2}$", s):
                    return s
                m_iso = re.match(r"^(\d{4})[/-](\d{1,2})[/-](\d{1,2})$", s)
                if m_iso:
                    return f"{m_iso.group(1)}-{int(m_iso.group(2)):02d}-{int(m_iso.group(3)):02d}"
                m_mdy = re.match(r"^(\d{1,2})[/-](\d{1,2})[/-](\d{4})$", s)
                if m_mdy:
                    return f"{m_mdy.group(3)}-{int(m_mdy.group(1)):02d}-{int(m_mdy.group(2)):02d}"
                if re.match(r"^\d+(\.\d+)?$", s):
                    serial = int(float(s))
                    if 1 <= serial <= 100000:
                        return (datetime.date(1899, 12, 30) + datetime.timedelta(days=serial)).isoformat()
                return s

            norm_fields = {_norm_h(f) for f in reader.fieldnames if f}

            def _has_any(*aliases: str) -> bool:
                return any(a in norm_fields for a in aliases)

            if not (
                _has_any("last_name", "lastname", "surname")
                and _has_any("first_name", "firstname")
                and _has_any("birthdate_yyyy-mm-dd", "birthdate", "birth_date", "date_of_birth", "birthday")
                and _has_any("sex", "gender")
            ):
                self._send_json(
                    400,
                    {
                        "error": (
                            "Spreadsheet header must include: LAST NAME, FIRST NAME, BIRTHDATE (YYYY-MM-DD), SEX "
                            "(optional: MIDDLE NAME, SUFFIX, BIRTH PLACE, CIVIL STATUS, CITIZENSHIP, "
                            "PROFESSION/ OCCUPATION, CONTACT NUMBER, EMAIL ADDRESS, HIGHEST EDUCATIONAL ATTAINMENT)."
                        )
                    },
                )
                return

            inserted = 0
            errors: list[dict[str, Any]] = []
            with ctx.db.transaction() as conn:
                existing_keys: dict[str, str] = {}
                for er in conn.execute("SELECT rbi_id, last_name, first_name, middle_name, suffix, birthdate FROM inhabitants").fetchall():
                    k = "|".join(
                        str(v or "").strip().lower()
                        for v in (er["last_name"], er["first_name"], er["middle_name"], er["suffix"], er["birthdate"])
                    )
                    existing_keys[k] = er["rbi_id"]

                for row_num, raw_row in enumerate(reader, start=2):
                    row = {_norm_h(k): (v or "").strip() for k, v in raw_row.items() if k}

                    def _pick(*aliases: str) -> str:
                        for a in aliases:
                            if row.get(a):
                                return row[a]
                        return ""

                    last = _pick("last_name", "lastname", "surname")
                    first = _pick("first_name", "firstname")
                    middle = _pick("middle_name", "middlename")
                    suffix = _pick("suffix", "ext", "extension", "name_extension")
                    birth_place = _pick("birth_place", "place_of_birth", "birthplace")
                    birth = _norm_date(_pick("birthdate_yyyy-mm-dd", "birthdate", "birth_date", "date_of_birth", "birthday"))
                    sx_raw = _pick("sex", "gender").lower()
                    sx = "Male" if sx_raw in ("male", "m") else ("Female" if sx_raw in ("female", "f") else "")
                    if not last or not first or not birth or not sx:
                        errors.append({"row": row_num, "message": "Missing required LAST NAME, FIRST NAME, BIRTHDATE, or valid SEX (Male/Female)."})
                        continue

                    person_key = "|".join(str(v or "").strip().lower() for v in (last, first, middle, suffix, birth))
                    if person_key in existing_keys:
                        mid_s = f" {middle}" if middle else ""
                        suf_s = f" {suffix}" if suffix else ""
                        errors.append({
                            "row": row_num,
                            "message": f'Duplicate resident "{last}, {first}{mid_s}{suf_s}" (born {birth}) already exists ({existing_keys[person_key]}).',
                        })
                        continue

                    hh_num = _pick("household_number", "household_no")
                    hh_row = conn.execute("SELECT id FROM households WHERE household_number = ?", (hh_num,)).fetchone() if hh_num else None
                    rbi_id = ctx.next_rbi_id(conn)
                    age = compute_age(birth)
                    conn.execute(
                        """
                        INSERT INTO inhabitants (
                            rbi_id, last_name, first_name, middle_name, suffix, place_of_birth, birthdate, sex,
                            civil_status, citizenship, occupation, contact_number, email, educational_attainment,
                            voter_status, is_senior, household_id, residency_status
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            rbi_id,
                            last,
                            first,
                            middle,
                            suffix,
                            birth_place,
                            birth,
                            sx,
                            _pick("civil_status", "marital_status") or "Single",
                            _pick("citizenship", "nationality") or "Filipino",
                            _pick("profession_occupation", "occupation", "profession"),
                            _pick("contact_number", "mobile_number", "contact", "phone", "phone_number"),
                            _pick("email_address", "email", "e-mail_address"),
                            _pick("highest_educational_attainment", "educational_attainment", "highest_attainment", "education"),
                            _pick("voter_status") or "Unregistered",
                            1 if age >= 60 else 0,
                            hh_row["id"] if hh_row else None,
                            "Active" if hh_row else "Unassigned",
                        ),
                    )
                    existing_keys[person_key] = rbi_id
                    inserted += 1
                ctx.db.log_audit(user["id"], user["username"], "IMPORT_CSV", "Import & Export", "inhabitants", f"Imported {inserted} rows", conn)
            ctx.hash_index.sync()
            self._send_json(200, {"importedCount": inserted, "skippedCount": len(errors), "errors": errors})

        def _handle_list_backups(self) -> None:
            ctx.db.backups_dir.mkdir(parents=True, exist_ok=True)
            files = []
            for p in ctx.db.backups_dir.glob("*.db"):
                st = p.stat()
                files.append({
                    "filename": p.name,
                    "sizeBytes": st.st_size,
                    "createdAt": datetime.datetime.fromtimestamp(st.st_mtime, datetime.timezone.utc).isoformat(),
                })
            files.sort(key=lambda x: x["createdAt"], reverse=True)
            db_st = ctx.db.db_path.stat() if ctx.db.db_path.exists() else None
            self._send_json(200, {
                "backups": files,
                "activeDatabase": {
                    "filename": ctx.db.db_path.name,
                    "sizeBytes": db_st.st_size if db_st else 0,
                    "updatedAt": datetime.datetime.fromtimestamp(db_st.st_mtime, datetime.timezone.utc).isoformat() if db_st else None,
                },
            })

    return RBIRequestHandler

def find_free_port(preferred: int = 8080) -> int:
    for port in (preferred, 8081, 8082, 8088, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return int(s.getsockname()[1])
            except OSError:
                continue
    return 0

def create_server(
    host: str = "127.0.0.1",
    port: int = 8080,
    db_path: str | Path = "data/rbi.db",
    seed_demo: bool = False,
    web_dir: Path | None = None,
) -> tuple[ThreadingHTTPServer, RBIAppContext]:
    ctx = RBIAppContext(db_path=db_path, seed_demo=seed_demo, web_dir=web_dir)
    actual_port = port if port == 0 else find_free_port(port)
    httpd = ThreadingHTTPServer((host, actual_port), make_handler(ctx))
    return httpd, ctx
