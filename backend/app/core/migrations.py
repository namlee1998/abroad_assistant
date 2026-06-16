"""
Lightweight database migration runner (Fix 5).

Replaces the old approach of running the entire schema.sql on every startup:
    cur.execute(schema_path.read_text())   ← previous code, no version tracking

What this module does:
  1. Creates a `schema_migrations` table if it doesn't exist.
  2. Reads all *.sql files from db/migrations/, sorted by filename.
  3. Skips migrations already recorded in schema_migrations.
  4. Runs each pending migration inside its own transaction; rolls back on error.
  5. Records successful migrations.

Usage (called from PostgresStore._ensure_schema):
    from app.core.migrations import run_migrations
    run_migrations(conn)          # pass an open psycopg connection
"""
from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger("aboard.migrations")

MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "db" / "migrations"

_CREATE_TRACKING_TABLE = """
CREATE TABLE IF NOT EXISTS schema_migrations (
  version     TEXT PRIMARY KEY,
  applied_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
"""


def run_migrations(conn) -> list[str]:
    """
    Apply all pending migrations in MIGRATIONS_DIR.

    Parameters
    ----------
    conn : psycopg.Connection
        An open psycopg connection.  Autocommit must be OFF (default).

    Returns
    -------
    list[str]
        List of migration filenames that were applied in this run.
    """
    with conn.cursor() as cur:
        cur.execute(_CREATE_TRACKING_TABLE)
        cur.execute("SELECT version FROM schema_migrations ORDER BY version")
        applied = {row["version"] for row in cur.fetchall()}

    migration_files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    if not migration_files:
        logger.warning("No migration files found in %s", MIGRATIONS_DIR)
        return []

    applied_now: list[str] = []
    for path in migration_files:
        version = path.name
        if version in applied:
            logger.debug("Migration already applied: %s", version)
            continue

        sql = path.read_text(encoding="utf-8")
        logger.info("Applying migration: %s", version)
        try:
            with conn.cursor() as cur:
                cur.execute(sql)
                cur.execute(
                    "INSERT INTO schema_migrations (version) VALUES (%s)", (version,)
                )
            conn.commit()
            applied_now.append(version)
            logger.info("Migration applied:  %s ✓", version)
        except Exception as exc:
            conn.rollback()
            logger.error("Migration FAILED: %s — %s", version, exc)
            raise RuntimeError(f"Migration {version!r} failed: {exc}") from exc

    if not applied_now:
        logger.debug("All migrations already applied (%d total)", len(applied))
    return applied_now
