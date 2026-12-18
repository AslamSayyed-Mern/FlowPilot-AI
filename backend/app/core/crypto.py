import base64
import hashlib
import json
from typing import Any

from cryptography.fernet import Fernet

from app.core.config import get_settings


def _get_fernet() -> Fernet:
    settings = get_settings()
    raw_key = (settings.user_credentials_key or settings.app_secret_key).encode("utf-8")
    digest = hashlib.sha256(raw_key).digest()
    fernet_key = base64.urlsafe_b64encode(digest)
    return Fernet(fernet_key)


def encrypt_credentials(data: dict[str, Any]) -> bytes:
    payload = json.dumps(data).encode("utf-8")
    return _get_fernet().encrypt(payload)


def decrypt_credentials(ciphertext: bytes) -> dict[str, Any]:
    raw = _get_fernet().decrypt(ciphertext)
    return json.loads(raw.decode("utf-8"))
