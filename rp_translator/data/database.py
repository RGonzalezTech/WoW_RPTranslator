"""RP Translator — rewrite messages in your WoW character's voice."""

import importlib.util
import json
import os
import sqlite3
import sys
from datetime import datetime

# ── Database ──────────────────────────────────────────────────────────────────

def _seed_schema_versions(conn):
    """Ensure _schema_versions table exists and backfill migration 1 for existing DBs."""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS _schema_versions (filename TEXT PRIMARY KEY)"
    )
    already = conn.execute(
        "SELECT COUNT(*) FROM _schema_versions"
    ).fetchone()[0]
    if already > 0:
        return
    # Check if voice_examples table already exists (state C: already migrated by old code)
    tbl = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='voice_examples'"
    ).fetchone()
    if tbl is not None:
        conn.execute(
            "INSERT INTO _schema_versions (filename) VALUES (?)",
            ("20251125214500-extract-voice-examples.py",),
        )
        conn.commit()


def _discover_migrations():
    """Return sorted list of (filename, fullpath) for .py migration files.

    Handles frozen (sys._MEIPASS) vs source (_app_dir()/migrations/).
    Returns empty list if the directory is missing.
    """
    if getattr(sys, "frozen", False):
        mig_dir = os.path.join(sys._MEIPASS, "migrations")
    else:
        mig_dir = os.path.join(_app_dir(), "migrations")

    if not os.path.isdir(mig_dir):
        return []

    files = []
    for fname in os.listdir(mig_dir):
        if fname.endswith(".py") and fname != "__init__.py":
            files.append((fname, os.path.join(mig_dir, fname)))
    files.sort(key=lambda x: x[0])
    return files


def _run_pending_migrations(conn):
    """Seed schema versions, then run any unapplied .py migration files.

    Each migration file must define an `up(conn)` function.
    Filenames are recorded in _schema_versions after successful execution.
    """
    _seed_schema_versions(conn)

    applied = set(
        r[0] for r in conn.execute("SELECT filename FROM _schema_versions").fetchall()
    )

    for filename, fullpath in _discover_migrations():
        if filename in applied:
            continue
        spec = importlib.util.spec_from_file_location(
            filename.rstrip(".py"), fullpath
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.up(conn)
        conn.execute(
            "INSERT INTO _schema_versions (filename) VALUES (?)", (filename,)
        )
        conn.commit()


MIGRATION_TEMPLATE = '''"""\
{description}\
"""


def up(conn):
    conn.executescript("""
        -- SQL here
    """)
'''


def _create_migration_template(description):
    """Create a timestamped migration file and return its path.

    Creates migrations/ directory under _app_dir() if it doesn't exist.
    The filename is YYYYMMDDHHMMSS-{description}.py.
    """
    mig_dir = os.path.join(_app_dir(), "migrations")
    os.makedirs(mig_dir, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    # Sanitize description for filename: lowercase, replace spaces/specials with hyphens
    safe = "".join(c if c.isalnum() or c == "-" else "-" for c in description.lower())
    safe = safe.strip("-")
    if not safe:
        safe = "migration"

    filename = f"{timestamp}-{safe}.py"
    filepath = os.path.join(mig_dir, filename)

    content = MIGRATION_TEMPLATE.format(description=description)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)

    return filepath


def init_db(conn=None):
    """Create tables if they don't exist. Runs pending migrations. Returns the connection."""
    if conn is None:
        conn = sqlite3.connect(_db_path())
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS _schema_versions (filename TEXT PRIMARY KEY)"
    )
    _run_pending_migrations(conn)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS characters (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            race TEXT NOT NULL,
            class TEXT NOT NULL,
            backstory TEXT DEFAULT '',
            notes TEXT DEFAULT '',
            voice_examples TEXT DEFAULT ''
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS voice_examples (
            id INTEGER PRIMARY KEY,
            character_id INTEGER NOT NULL,
            before_text TEXT NOT NULL,
            after_text TEXT NOT NULL,
            FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE CASCADE
        )
    """)
    conn.commit()
    return conn


def _app_dir():
    """Writable directory for data files. Exe dir when frozen, script dir otherwise."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    # database.py is two levels deep (rp_translator/data/), so go up to project root
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _db_path():
    """Path to characters.db alongside the app."""
    return os.path.join(_app_dir(), "characters.db")


def add_character(conn, name, race, class_, backstory, notes):
    """Insert a character; returns the new row id."""
    cur = conn.execute(
        "INSERT INTO characters (name, race, class, backstory, notes) "
        "VALUES (?, ?, ?, ?, ?)",
        (name, race, class_, backstory, notes),
    )
    conn.commit()
    return cur.lastrowid


def get_character(conn, id):
    """Return a character dict by id, or None."""
    row = conn.execute(
        "SELECT id, name, race, class, backstory, notes "
        "FROM characters WHERE id = ?",
        (id,),
    ).fetchone()
    if row is None:
        return None
    return {
        "id": row[0],
        "name": row[1],
        "race": row[2],
        "class": row[3],
        "backstory": row[4],
        "notes": row[5],
    }


def list_characters(conn):
    """Return all characters as a list of dicts (id + name for dropdown)."""
    rows = conn.execute(
        "SELECT id, name FROM characters ORDER BY name"
    ).fetchall()
    return [{"id": r[0], "name": r[1]} for r in rows]


def update_character(conn, id, **fields):
    """Update character fields by id. Returns True if a row was updated."""
    if not fields:
        return False
    allowed = {"name", "race", "class", "backstory", "notes"}
    sets = []
    values = []
    for k, v in fields.items():
        if k in allowed:
            sets.append(f"{k} = ?")
            values.append(v)
    if not sets:
        return False
    values.append(id)
    cur = conn.execute(
        f"UPDATE characters SET {', '.join(sets)} WHERE id = ?", values
    )
    conn.commit()
    return cur.rowcount > 0


def delete_character(conn, id):
    """Delete a character by id. Returns True if a row was deleted."""
    cur = conn.execute("DELETE FROM characters WHERE id = ?", (id,))
    conn.commit()
    return cur.rowcount > 0
