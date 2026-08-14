"""
kv_store.py — tiny persistence helper for JSON blobs.

Backs onto Turso (https://turso.tech) when TURSO_DATABASE_URL / TURSO_AUTH_TOKEN
are set in the environment — this is what makes data survive Render's free-tier
spin-downs, since Render's free web services have an ephemeral local disk.

Falls back to plain local JSON files (path = f"{key}.json") when those env vars
aren't set, so local dev needs zero extra setup.
"""

import json
import os

TURSO_DATABASE_URL = os.getenv("TURSO_DATABASE_URL")
TURSO_AUTH_TOKEN = os.getenv("TURSO_AUTH_TOKEN")

_conn = None


def _get_conn():
    global _conn
    if _conn is None:
        import libsql
        _conn = libsql.connect(database=TURSO_DATABASE_URL, auth_token=TURSO_AUTH_TOKEN)
        _conn.execute("CREATE TABLE IF NOT EXISTS kv_store (key TEXT PRIMARY KEY, value TEXT)")
        _conn.commit()
    return _conn


def kv_get(key: str, default):
    """Return the JSON-decoded value for key, or default if missing/unset."""
    if TURSO_DATABASE_URL:
        conn = _get_conn()
        row = conn.execute("SELECT value FROM kv_store WHERE key = ?", (key,)).fetchone()
        if row is None:
            return default
        try:
            return json.loads(row[0])
        except Exception:
            return default
    else:
        path = f"{key}.json"
        if not os.path.exists(path):
            return default
        try:
            with open(path, "r") as f:
                return json.load(f)
        except Exception:
            return default


def kv_set(key: str, value) -> None:
    """JSON-encode and persist value under key."""
    if TURSO_DATABASE_URL:
        conn = _get_conn()
        conn.execute(
            "INSERT INTO kv_store (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, json.dumps(value)),
        )
        conn.commit()
    else:
        path = f"{key}.json"
        with open(path, "w") as f:
            json.dump(value, f, indent=2)


def kv_delete(key: str) -> None:
    """Remove key entirely (used for clearing saved game state)."""
    if TURSO_DATABASE_URL:
        conn = _get_conn()
        conn.execute("DELETE FROM kv_store WHERE key = ?", (key,))
        conn.commit()
    else:
        path = f"{key}.json"
        if os.path.exists(path):
            os.remove(path)
