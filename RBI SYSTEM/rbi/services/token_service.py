from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from pathlib import Path
from typing import Any

class TokenService:

    def __init__(self, data_dir: Path) -> None:
        self.secret_path = data_dir / ".session_secret"
        self.secret = self._load_or_create_secret()

    def _load_or_create_secret(self) -> bytes:
        env_secret = os.environ.get("RBI_SESSION_SECRET", "").strip()
        if env_secret:
            return env_secret.encode("utf-8")
        self.secret_path.parent.mkdir(parents=True, exist_ok=True)
        if self.secret_path.exists():
            raw = self.secret_path.read_text(encoding="utf-8").strip()
            if len(raw) >= 32:
                return raw.encode("utf-8")
        generated = secrets.token_hex(32)
        self.secret_path.write_text(generated, encoding="utf-8")
        return generated.encode("utf-8")

    @staticmethod
    def _b64e(data: bytes) -> str:
        return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

    @staticmethod
    def _b64d(text: str) -> bytes:
        pad = "=" * ((4 - len(text) % 4) % 4)
        return base64.urlsafe_b64decode((text + pad).encode("ascii"))

    def sign(self, user: dict[str, Any], ttl_seconds: int = 12 * 3600) -> str:
        payload = {
            "id": user["id"],
            "username": user["username"],
            "full_name": user["full_name"],
            "role": user["role"],
            "status": user.get("status", "active"),
            "exp": int(time.time()) + ttl_seconds,
        }
        encoded = self._b64e(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
        sig = hmac.new(self.secret, encoded.encode("ascii"), hashlib.sha256).digest()
        return f"{encoded}.{self._b64e(sig)}"

    def verify(self, token: str) -> dict[str, Any] | None:
        if not token or "." not in token:
            return None
        try:
            encoded, sig_b64 = token.split(".", 1)
            expected = hmac.new(self.secret, encoded.encode("ascii"), hashlib.sha256).digest()
            provided = self._b64d(sig_b64)
            if not hmac.compare_digest(expected, provided):
                return None
            payload = json.loads(self._b64d(encoded).decode("utf-8"))
            if int(payload.get("exp", 0)) < int(time.time()):
                return None
            return payload
        except Exception:
            return None
