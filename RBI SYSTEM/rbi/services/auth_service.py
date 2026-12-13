from __future__ import annotations

import hashlib
import hmac
import secrets
from typing import Any

from database.db_manager import DatabaseManager

VALID_ROLES = ("admin", "staff", "health_officer")

class PermissionErrorRBI(PermissionError):
    pass

class AuthService:

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    @staticmethod
    def hash_password(password: str) -> str:
        salt = secrets.token_hex(16)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000)
        return f"{salt}:{dk.hex()}"

    @staticmethod
    def verify_password(password: str, stored_hash: str) -> bool:
        if ":" not in stored_hash:
            return False
        salt, expected_hex = stored_hash.split(":", 1)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000)
        return hmac.compare_digest(dk.hex(), expected_hex)

    def needs_first_run_setup(self) -> bool:
        with self.db.transaction() as conn:
            count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            return count == 0

    def claim_initial_admin(
        self, username: str, full_name: str, password: str
    ) -> dict[str, Any]:
        username = username.strip()
        full_name = full_name.strip()
        if len(username) < 3:
            raise ValueError("Username must be at least 3 characters.")
        if len(full_name) < 2:
            raise ValueError("Full name is required.")
        if len(password) < 8:
            raise ValueError("Password must be at least 8 characters.")

        with self.db.transaction() as conn:
            if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] > 0:
                raise ValueError("Administrator account already exists.")
            cur = conn.execute(
                """
                INSERT INTO users (username, password_hash, full_name, role, status)
                VALUES (?, ?, ?, 'admin', 'active')
                """,
                (username, self.hash_password(password), full_name),
            )
            uid = cur.lastrowid
            self.db.log_audit(uid, username, "BOOTSTRAP_ADMIN", "Authentication", uid, "Claimed initial admin", conn)
            return {"id": uid, "username": username, "full_name": full_name, "role": "admin", "status": "active"}

    def register_staff(
        self, username: str, full_name: str, password: str
    ) -> dict[str, Any]:
        username = username.strip()
        full_name = full_name.strip()
        if len(username) < 3:
            raise ValueError("Username must be at least 3 characters.")
        if len(full_name) < 2:
            raise ValueError("Full name is required.")
        if len(password) < 8:
            raise ValueError("Password must be at least 8 characters.")

        with self.db.transaction() as conn:
            existing = conn.execute(
                "SELECT id FROM users WHERE lower(username) = lower(?)",
                (username,),
            ).fetchone()
            if existing:
                raise ValueError("Username is already taken.")
            cur = conn.execute(
                """
                INSERT INTO users (username, password_hash, full_name, role, status)
                VALUES (?, ?, ?, 'staff', 'active')
                """,
                (username, self.hash_password(password), full_name),
            )
            uid = cur.lastrowid
            self.db.log_audit(uid, username, "SELF_REGISTER", "Authentication", uid, "Registered staff account", conn)
            return {"id": uid, "username": username, "full_name": full_name, "role": "staff", "status": "active"}

    def reset_password_with_admin(self, username: str, admin_password: str, new_password: str) -> None:
        username = username.strip()
        if not username or not admin_password:
            raise ValueError("Username and administrator password are required.")
        if len(new_password) < 8:
            raise ValueError("New password must be at least 8 characters.")

        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT id, username, status FROM users WHERE lower(username) = lower(?)",
                (username,),
            ).fetchone()
            admins = conn.execute(
                "SELECT password_hash FROM users WHERE role = 'admin' AND status = 'active'"
            ).fetchall()
            admin_ok = any(self.verify_password(admin_password, a["password_hash"]) for a in admins)
            if not row or row["status"] != "active" or not admin_ok:
                raise ValueError("Invalid username or administrator password.")
            conn.execute(
                "UPDATE users SET password_hash = ?, updated_at = datetime('now') WHERE id = ?",
                (self.hash_password(new_password), row["id"]),
            )
            self.db.log_audit(
                row["id"],
                row["username"],
                "PASSWORD_RESET",
                "Authentication",
                row["id"],
                "Reset password with administrator verification",
                conn,
            )

    def authenticate(self, username: str, password: str) -> dict[str, Any] | None:
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT id, username, password_hash, full_name, role, status FROM users WHERE lower(username) = lower(?)",
                (username.strip(),),
            ).fetchone()
            if not row or row["status"] != "active":
                return None
            if not self.verify_password(password, row["password_hash"]):
                return None
            user = {
                "id": row["id"],
                "username": row["username"],
                "full_name": row["full_name"],
                "role": row["role"],
                "status": row["status"],
            }
            self.db.log_audit(user["id"], user["username"], "LOGIN", "Authentication", user["id"], f"Signed in ({user['role']})", conn)
            return user

    @staticmethod
    def require_role(actor: dict[str, Any], *allowed: str) -> None:
        if not actor or actor.get("role") not in allowed:
            raise PermissionErrorRBI(f"Access denied. Allowed roles: {', '.join(allowed)}.")

    def create_user(
        self, actor: dict[str, Any], username: str, full_name: str, password: str, role: str
    ) -> dict[str, Any]:
        self.require_role(actor, "admin")
        if role not in VALID_ROLES:
            raise ValueError(f"Role must be one of {VALID_ROLES}.")
        if len(password) < 8:
            raise ValueError("Password must be at least 8 characters.")
        with self.db.transaction() as conn:
            cur = conn.execute(
                "INSERT INTO users (username, password_hash, full_name, role, status) VALUES (?, ?, ?, ?, 'active')",
                (username.strip(), self.hash_password(password), full_name.strip(), role),
            )
            uid = cur.lastrowid
            self.db.log_audit(actor["id"], actor["username"], "CREATE_USER", "Users", uid, f"Created {role} {username}", conn)
            return {"id": uid, "username": username.strip(), "full_name": full_name.strip(), "role": role, "status": "active"}

    def list_users(self, actor: dict[str, Any]) -> list[dict[str, Any]]:
        self.require_role(actor, "admin")
        with self.db.transaction() as conn:
            rows = conn.execute(
                "SELECT id, username, full_name, role, status, created_at FROM users ORDER BY id ASC"
            ).fetchall()
            return [dict(r) for r in rows]
