"""
app/config.py — Centralised settings loaded from backend/.env
=============================================================
Loads backend/.env using the Python standard library only (no third-party
packages required).  Real OS environment variables always win over .env values
(12-factor app safe).

Usage anywhere in the app:
    from app.config import settings
    print(settings.DATABASE_URL)
"""

from __future__ import annotations

import os
from pathlib import Path


def _load_dotenv(env_path: Path) -> None:
    """
    Minimal .env parser — reads KEY=VALUE lines (no interpolation needed).
    Rules:
      • Lines starting with # are comments and are skipped.
      • Blank lines are skipped.
      • Values may be optionally quoted with ' or ".
      • Already-set OS env vars are NOT overwritten (override=False behaviour).
    """
    if not env_path.exists():
        return
    with env_path.open(encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip()
            # Strip optional surrounding quotes
            if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
                value = value[1:-1]
            # Only set if not already in the environment
            if key and key not in os.environ:
                os.environ[key] = value


# ── Load .env from the backend/ root (parent of the app/ package) ─────────────
_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
_load_dotenv(_ENV_FILE)


class Settings:
    """
    Thin settings container.  All values are read from environment variables
    (populated by .env via load_dotenv above).

    Adding a new setting:
      1. Add it to .env  (and .env.example with a placeholder value).
      2. Add a property here.
    """

    # ── Database ───────────────────────────────────────────────────────────────
    @property
    def DATABASE_URL(self) -> str:
        url = os.getenv("DATABASE_URL", "sqlite:///./vyapaarvoice.db")
        # Guard: reject any attempt to use PostgreSQL in this project
        if url.startswith("postgresql") or url.startswith("postgres"):
            raise EnvironmentError(
                "PostgreSQL is not supported in this project. "
                "DATABASE_URL must start with 'sqlite:///'."
            )
        return url

    @property
    def DB_ECHO(self) -> bool:
        """Echo all SQL statements when True (useful for debugging)."""
        return os.getenv("DB_ECHO", "false").lower() == "true"

    # ── Security ───────────────────────────────────────────────────────────────
    @property
    def SECRET_KEY(self) -> str:
        key = os.getenv("SECRET_KEY", "")
        if not key or key == "replace_with_a_long_random_secret":
            # Warn in dev; in production you'd raise here
            import warnings
            warnings.warn(
                "SECRET_KEY is not set or is using the placeholder value. "
                "Set a strong secret in backend/.env before going to production.",
                stacklevel=2,
            )
        return key

    # ── Derived helpers ────────────────────────────────────────────────────────
    @property
    def DB_FILE_PATH(self) -> str | None:
        """
        Return the filesystem path of the SQLite file, or None for in-memory DBs.
        Strips the 'sqlite:///' prefix and resolves relative paths against backend/.
        """
        url = self.DATABASE_URL
        if not url.startswith("sqlite:///"):
            return None
        raw = url[len("sqlite:///"):]         # e.g.  ./vyapaarvoice.db
        if raw.startswith("/"):               # absolute path already
            return raw
        backend_dir = Path(__file__).resolve().parent.parent
        return str((backend_dir / raw).resolve())


# Single shared instance — import this everywhere
settings = Settings()
