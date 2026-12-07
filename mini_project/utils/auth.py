"""User authentication and secure PBKDF2-HMAC-SHA256 password hashing."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from utils.database import create_user, get_user_by_email

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PBKDF2_ITERATIONS = 260_000


def hash_password(password: str) -> str:
    """Hash a plaintext password using PBKDF2-HMAC-SHA256 and a random 16-byte salt."""
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2 hash in constant time."""
    try:
        scheme, iter_str, salt_hex, digest_hex = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except Exception:
        return False

    candidate = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
    )
    return hmac.compare_digest(candidate, expected)


def validate_registration_inputs(
    name: str,
    email: str,
    password: str,
    confirm_password: str,
) -> List[str]:
    """Validate registration form inputs and return a list of error strings."""
    errors: List[str] = []
    if len(name.strip()) < 2:
        errors.append("Full name must be at least 2 characters.")
    if not EMAIL_REGEX.match(email.strip()):
        errors.append("Please enter a valid email address.")
    if len(password) < 6:
        errors.append("Password must be at least 6 characters long.")
    if password != confirm_password:
        errors.append("Passwords do not match.")
    return errors


def register_user(
    name: str,
    email: str,
    password: str,
    confirm_password: str,
    db_path: Optional[Path] = None,
) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    """Register a new user after input validation and secure password hashing."""
    errors = validate_registration_inputs(name, email, password, confirm_password)
    if errors:
        return False, None, " ".join(errors)

    pw_hash = hash_password(password)
    ok, user_id, msg = create_user(name, email, pw_hash, db_path=db_path)
    if not ok or user_id is None:
        return False, None, msg

    user = {
        "id": user_id,
        "name": name.strip(),
        "email": email.strip().lower(),
    }
    return True, user, msg


def authenticate_user(
    email: str,
    password: str,
    db_path: Optional[Path] = None,
) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    """Authenticate an existing user by email and password."""
    cleaned_email = email.strip().lower()
    if not cleaned_email or not password:
        return False, None, "Please enter both email and password."

    record = get_user_by_email(cleaned_email, db_path=db_path)
    if not record or not verify_password(password, record["password_hash"]):
        return False, None, "Invalid email or password."

    public_user = {
        "id": int(record["id"]),
        "name": record["name"],
        "email": record["email"],
        "created_at": record["created_at"],
    }
    return True, public_user, f"Welcome back, {record['name']}!"
