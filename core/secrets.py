"""
Secret resolution for INDB.

No secret has a hardcoded literal fallback anywhere in the codebase. Behaviour
depends on INDB_ENV:

- production / staging: a missing secret raises at startup. Failing loudly beats
  running on a value that is printed in a public repository.
- development (default): an ephemeral random value is generated per process, so
  issued tokens simply stop working after a restart.

Master key resolution lives here too, because the AES-256-GCM key is 32 raw bytes
and raw bytes cannot travel through an environment variable — it needs base64.
"""

import base64
import logging
import os
import secrets as _secrets
from typing import Dict

logger = logging.getLogger("indb.secrets")

PRODUCTION_ENVS = {"production", "prod", "staging"}

MASTER_KEY_BYTES = 32
KEYRING_SERVICE = "indb"
KEYRING_USER = "master-key"

_ephemeral: Dict[str, str] = {}


def is_production() -> bool:
    """True when INDB_ENV marks a deployed environment."""
    return os.getenv("INDB_ENV", "development").strip().lower() in PRODUCTION_ENVS


def require_secret(name: str, purpose: str) -> str:
    """
    Resolve a secret from the environment.

    Args:
        name: environment variable name, e.g. "JWT_SECRET"
        purpose: what breaks without it, used in the error message

    Raises:
        RuntimeError: in production when the variable is unset or empty.
    """
    value = os.getenv(name, "").strip()
    if value:
        return value

    if is_production():
        raise RuntimeError(
            f"{name} is not set and is required in production ({purpose}). "
            f"Set it with: fly secrets set {name}=<value>"
        )

    if name not in _ephemeral:
        _ephemeral[name] = _secrets.token_urlsafe(32)
        logger.warning(
            "%s is not set — generated an ephemeral development value (%s). "
            "It changes on every restart and must never be used in production.",
            name,
            purpose,
        )
    return _ephemeral[name]


def _decode_master_key(raw: bytes, source: str) -> bytes:
    if len(raw) != MASTER_KEY_BYTES:
        raise RuntimeError(
            f"{source} is {len(raw)} bytes, expected {MASTER_KEY_BYTES}"
        )
    return raw


def _key_from_keyring() -> bytes:
    """Read the master key from the OS keyring. Never creates an entry."""
    try:
        import keyring
    except ImportError as exc:
        raise RuntimeError(
            "Master key is missing. Set INDB_MASTER_KEY_B64 or INDB_MASTER_KEY, "
            "or install the keyring package and store the key in the OS keyring "
            f"(service {KEYRING_SERVICE!r}, account {KEYRING_USER!r}, "
            "base64 of 32 raw bytes). A plain key file next to the database is not used."
        ) from exc
    try:
        stored = keyring.get_password(KEYRING_SERVICE, KEYRING_USER)
    except Exception as exc:
        raise RuntimeError(
            "Master key is not in the environment and the OS keyring could not be read "
            f"({exc}). Set INDB_MASTER_KEY_B64. A plain key file next to the database is not used."
        ) from exc
    if not stored or not stored.strip():
        raise RuntimeError(
            "Master key is missing. Set INDB_MASTER_KEY_B64 or INDB_MASTER_KEY, "
            f"or store it in the OS keyring as service {KEYRING_SERVICE!r}, "
            f"account {KEYRING_USER!r} (base64 of 32 raw bytes). "
            "Refusing to create a plain key file next to the database."
        )
    try:
        raw = base64.b64decode(stored.strip(), validate=True)
    except Exception as exc:
        raise RuntimeError(
            f"OS keyring entry {KEYRING_SERVICE}/{KEYRING_USER} is not valid base64: {exc}"
        ) from exc
    return _decode_master_key(raw, f"OS keyring entry {KEYRING_SERVICE}/{KEYRING_USER}")


def load_master_key() -> bytes:
    """
    Resolve the AES-256-GCM master key of the storage engine.

    Priority:
        1. INDB_MASTER_KEY_B64 — base64 of 32 raw bytes
        2. INDB_MASTER_KEY     — legacy plain text of exactly 32 bytes
        3. OS keyring          — service "indb", account "master-key", same base64

    Raises RuntimeError when no key is available. Does not read or write a key file.
    """
    b64 = os.getenv("INDB_MASTER_KEY_B64", "").strip()
    if b64:
        try:
            raw = base64.b64decode(b64, validate=True)
        except Exception as exc:
            raise RuntimeError(f"INDB_MASTER_KEY_B64 is not valid base64: {exc}") from exc
        return _decode_master_key(raw, "INDB_MASTER_KEY_B64")

    legacy = os.getenv("INDB_MASTER_KEY", "")
    if legacy:
        raw = legacy.encode() if isinstance(legacy, str) else legacy
        if len(raw) != MASTER_KEY_BYTES:
            raise RuntimeError(
                f"INDB_MASTER_KEY is {len(raw)} bytes, expected {MASTER_KEY_BYTES}. "
                "Prefer INDB_MASTER_KEY_B64 for keys that are not printable text."
            )
        logger.warning(
            "INDB_MASTER_KEY (plain) is deprecated — migrate to INDB_MASTER_KEY_B64."
        )
        return raw

    return _key_from_keyring()


def generate_master_key_b64() -> str:
    """Fresh master key as base64, ready to paste into a secret store."""
    return base64.b64encode(_secrets.token_bytes(MASTER_KEY_BYTES)).decode()
