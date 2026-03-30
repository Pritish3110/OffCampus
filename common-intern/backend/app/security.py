import base64
import hashlib
import hmac
import secrets
from typing import Tuple

from cryptography.fernet import Fernet

from .config import settings


PASSWORD_SCHEME = "pbkdf2_sha256"
PASSWORD_ITERATIONS = 390000


def _build_fernet_key() -> bytes:
    if settings.fernet_key:
        return settings.fernet_key.encode("utf-8")

    digest = hashlib.sha256(settings.secret_key.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def get_fernet() -> Fernet:
    return Fernet(_build_fernet_key())


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    derived_key = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PASSWORD_ITERATIONS,
    )
    password_hash = base64.urlsafe_b64encode(derived_key).decode("utf-8")
    return f"{PASSWORD_SCHEME}${PASSWORD_ITERATIONS}${salt}${password_hash}"


def verify_password(password: str, stored_value: str) -> bool:
    algorithm, raw_iterations, salt, password_hash = stored_value.split("$", 3)
    if algorithm != PASSWORD_SCHEME:
        return False

    derived_key = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        int(raw_iterations),
    )
    candidate = base64.urlsafe_b64encode(derived_key).decode("utf-8")
    return hmac.compare_digest(candidate, password_hash)


def encrypt_secret(value: str) -> str:
    return get_fernet().encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_secret(value: str) -> str:
    return get_fernet().decrypt(value.encode("utf-8")).decode("utf-8")


def create_session_token() -> Tuple[str, str]:
    raw_token = secrets.token_urlsafe(48)
    hashed_token = hash_token(raw_token)
    return raw_token, hashed_token


def hash_token(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()

