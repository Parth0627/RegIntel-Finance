"""Password hashing and policy.

- bcrypt with cost 12. bcrypt only reads 72 bytes, so longer passwords are rejected rather
  than silently truncated.
- Policy: 10 to 72 bytes (UTF-8, after NFKC normalisation), not one of the 1,000 most common
  passwords (also after removing trailing digits and symbols, so "password12345" is refused),
  and not containing the email name or the display name.
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import bcrypt

BCRYPT_ROUNDS = 12
MIN_LENGTH = 10
MAX_BYTES = 72
_COMMON_FILE = Path(__file__).with_name("common_passwords.txt")


class PasswordPolicyError(ValueError):
    """Raised with a user-facing reason when a password does not meet the policy."""


def normalise(password: str) -> str:
    return unicodedata.normalize("NFKC", password)


@lru_cache(maxsize=1)
def _common_passwords() -> frozenset[str]:
    words = set()
    for line in _COMMON_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            words.add(line.lower())
    return frozenset(words)


def _base_word(text: str) -> str:
    return re.sub(r"[\W\d_]+$", "", text)


def check_policy(password: str, email: str | None = None, display_name: str | None = None) -> None:
    pw = normalise(password)
    if len(pw) < MIN_LENGTH:
        raise PasswordPolicyError(f"Password must be at least {MIN_LENGTH} characters.")
    if len(pw.encode("utf-8")) > MAX_BYTES:
        raise PasswordPolicyError(f"Password must be at most {MAX_BYTES} bytes.")
    lowered = pw.lower()
    common = _common_passwords()
    if lowered in common or _base_word(lowered) in common:
        raise PasswordPolicyError("This password is too common. Choose a less predictable one.")
    parts = []
    if email:
        parts.append(email.split("@", 1)[0].lower())
    if display_name:
        parts.extend(p.lower() for p in re.split(r"\s+", display_name.strip()) if p)
    for part in parts:
        if len(part) >= 3 and part in lowered:
            raise PasswordPolicyError("Password must not contain your email name or display name.")


def hash_password(password: str) -> str:
    pw = normalise(password).encode("utf-8")
    return bcrypt.hashpw(pw, bcrypt.gensalt(rounds=BCRYPT_ROUNDS)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    pw = normalise(password).encode("utf-8")
    if len(pw) > MAX_BYTES:
        return False
    try:
        return bcrypt.checkpw(pw, password_hash.encode("ascii"))
    except ValueError:
        return False


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    return hash_password("dummy-password-for-timing-only")


def burn_equal_time(password: str) -> None:
    """Do the same bcrypt work as a real check.

    An unknown email then takes as long as a wrong password.
    """
    verify_password(password, _dummy_hash())
