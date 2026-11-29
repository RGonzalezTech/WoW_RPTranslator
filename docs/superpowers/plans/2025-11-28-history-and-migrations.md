# History & Migrations Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a translation history panel and formalize database migrations so the .exe can be upgraded in-place without breaking existing .db files.

**Architecture:** Add a `migrations/` directory with timestamped migration files, a `_schema_versions` table that tracks applied migrations, and state-detection logic that backfills already-applied migrations on first boot after upgrade. Add a `translations` table and a scrollable history panel below the result area.

**Tech Stack:** Python 3.x, SQLite (stdlib), tkinter (stdlib), `importlib.util` for dynamic migration loading.

**Spec:** `docs/superpowers/specs/2025-11-25-rp-translator-design.md` (history was listed as v2 non-goal — this makes it v1)

## Global Constraints

- Python 3.x + tkinter + SQLite — zero new dependencies
- `migrations/` directory must be bundled with PyInstaller (add `--add-data "migrations;migrations"` to build-exe.yml)
- Migration files use `importlib.util` (not `import`) because filenames start with timestamps
- `.db` lives alongside the .exe (`sys.executable` dir when frozen, script dir otherwise)
- Backward-compatible: existing deployed .db files must upgrade without user intervention

## Review Focus

- Deployed .db from the current release (voice_examples table exists, no _schema_versions) — migration system detects and backfills
- Deployed .db from pre-migration release (voice_examples as TEXT column on characters) — migration 1 runs and migrates data
- Fresh install (no .db) — baseline creates everything, all migrations run, no backfill needed
- PyInstaller frozen mode — migration files discovered from `sys._MEIPASS`, not script directory
- Missing migrations directory — bare `except` handles gracefully, app still boots

---

### Task 1: Migration Infrastructure

**Files:**
- Create: `migrations/__init__.py` (empty)
- Create: `migrations/20251125214500-extract-voice-examples.py`
- Modify: `rp_translator.py` — add migration system functions, add `--create-migration` CLI
- Test: `test_rp_translator.py` — new test class for migration system

**Interfaces:**
- Consumes: existing `init_db(conn)`, `_app_dir()`, `_db_path()`
- Produces:
  - `_discover_migrations() -> list[tuple[str, str]]` — returns [(filename, fullpath), ...] sorted, handles frozen vs source
  - `_run_pending_migrations(conn) -> None` — calls _seed_schema_versions first, then runs unapplied .py files
  - `_seed_schema_versions(conn) -> None` — if _schema_versions empty, detects state and backfills
  - `_create_migration_template(description: str) -> str` — creates timestamped file, returns path
  - `--create-migration` CLI flag on `rp_translator.py`

- [ ] **Step 1: Write test for _seed_schema_versions — State C (current release backfill)**

```python
def test_seed_schema_versions_state_c_already_migrated(conn):
    """If voice_examples table exists but _schema_versions is empty, backfill migration 1."""
    # Setup: create tables as current release does (characters + voice_examples)
    conn.execute("CREATE TABLE characters (id INTEGER PRIMARY KEY, name TEXT, voice_examples TEXT DEFAULT '')")
    conn.execute("CREATE TABLE voice_examples (id INTEGER PRIMARY KEY, character_id INTEGER)")
    # No _schema_versions table yet
    from rp_translator import _seed_schema_versions
    _seed_schema_versions(conn)
    rows = conn.execute("SELECT filename FROM _schema_versions").fetchall()
    assert len(rows) == 1
    assert "extract-voice-examples" in rows[0][0]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest test_rp_translator.py::test_seed_schema_versions_state_c_already_migrated -v`
Expected: FAIL (function not defined)

- [ ] **Step 3: Implement `_seed_schema_versions(conn)` in rp_translator.py**

Logic: if `_schema_versions` is empty, check if `voice_examples` table exists in `sqlite_master`. If yes, insert the retroactive migration filename (hardcoded). If not, do nothing — migrations will run.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest test_rp_translator.py::test_seed_schema_versions_state_c_already_migrated -v`
Expected: PASS

- [ ] **Step 5: Write test for _seed_schema_versions — State A (fresh install)**

```python
def test_seed_schema_versions_state_a_fresh_install(conn):
    """Fresh install: no tables, _schema_versions stays empty, migrations will run."""
    # conn is empty :memory: db — init_db hasn't run yet
    # We only create _schema_versions table (as init_db would)
    conn.execute("CREATE TABLE IF NOT EXISTS _schema_versions (filename TEXT PRIMARY KEY)")
    from rp_translator import _seed_schema_versions
    _seed_schema_versions(conn)
    rows = conn.execute("SELECT filename FROM _schema_versions").fetchall()
    assert rows == []  # nothing backfilled, migrations will handle it
```

- [ ] **Step 6: Write test for _seed_schema_versions — State B (pre-migration, old column)**

```python
def test_seed_schema_versions_state_b_old_column(conn):
    """Pre-migration: characters table exists with voice_examples column, no separate table."""
    conn.execute("CREATE TABLE characters (id INTEGER PRIMARY KEY, name TEXT, voice_examples TEXT DEFAULT '')")
    # voice_examples table does NOT exist
    from rp_translator import _seed_schema_versions
    _seed_schema_versions(conn)
    rows = conn.execute("SELECT filename FROM _schema_versions").fetchall()
    assert rows == []  # not backfilled — migration 1 will run and handle it
```

- [ ] **Step 7: Implement `_discover_migrations()`**

Returns sorted list of (filename, fullpath) tuples. Handles frozen (`sys._MEIPASS`) vs source (`_app_dir()/migrations/`). Returns empty list if directory is missing.

- [ ] **Step 8: Write test for _discover_migrations**

```python
def test_discover_migrations_empty_dir(tmp_path):
    """Returns empty list when migrations dir has no .py files."""
    import os, sys
    from unittest.mock import patch
    # We need to mock _app_dir — test via temp dir
    ...

def test_discover_migrations_sorts_by_filename():
    """Filenames are sorted (timestamp order)."""
    ...
```

- [ ] **Step 9: Implement `_run_pending_migrations(conn)`**

1. Call `_seed_schema_versions(conn)` first
2. Get applied set from `_schema_versions`
3. Discover migration files, filter to unapplied
4. For each: import via `importlib.util.spec_from_file_location` + `module_from_spec`, call `module.up(conn)`, record filename in `_schema_versions`

- [ ] **Step 10: Write test for _run_pending_migrations — runs unapplied migration**

```python
def test_run_pending_migrations_runs_unapplied(conn, tmp_path):
    """Unapplied migration file gets imported and executed."""
    import os
    # Create a temp migration file
    mig_dir = tmp_path / "migrations"
    mig_dir.mkdir()
    mig_file = mig_dir / "20251201000000-test-migration.py"
    mig_file.write_text("""
def up(conn):
    conn.execute("CREATE TABLE test_mig (id INTEGER PRIMARY KEY)")
""")
    # Mock _discover_migrations to return our temp file
    ...
    _run_pending_migrations(conn)
    # Verify table was created
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    assert "test_mig" in tables
    # Verify recorded in _schema_versions
    assert conn.execute("SELECT COUNT(*) FROM _schema_versions").fetchone()[0] == 1
```

- [ ] **Step 11: Write test for _run_pending_migrations — skips already-applied**

```python
def test_run_pending_migrations_skips_applied(conn, tmp_path):
    """Already-applied migrations are not re-executed."""
    ...
    # Pre-insert a row in _schema_versions for the migration
    conn.execute("INSERT INTO _schema_versions VALUES ('20251201000000-test-migration.py')")
    # The migration file creates a table — but a flag file tracks whether it ran
    side_effect_file = tmp_path / "executed"
    mig_dir = tmp_path / "migrations"
    mig_dir.mkdir()
    mig_file = mig_dir / "20251201000000-test-migration.py"
    mig_file.write_text(f"def up(conn):\n    open('{side_effect_file}', 'w').write('ran')")
    ...
    _run_pending_migrations(conn)
    # Should NOT have executed — file not written
    assert not side_effect_file.exists()
```

- [ ] **Step 12: Integrate into `init_db(conn)`**

Add `CREATE TABLE IF NOT EXISTS _schema_versions (filename TEXT PRIMARY KEY)` to `init_db`. Call `_run_pending_migrations(conn)` after the baseline `CREATE TABLE` statements. Remove the old `_migrate_voice_examples(conn)` call (migration 1 handles it).

- [ ] **Step 13: Add `--create-migration` CLI**

Add argparse to `if __name__ == "__main__"` block. If `--create-migration "description"` is passed, call `_create_migration_template(description)` and exit. Otherwise, launch GUI as normal.

`_create_migration_template` generates `migrations/YYYYMMDDHHMMSS-description.py`:

```python
"""Description here."""
def up(conn):
    conn.executescript("""
        -- SQL here
    """)
```

- [ ] **Step 14: Write test for --create-migration CLI**

```python
def test_create_migration_creates_file(tmp_path):
    """Running --create-migration generates a timestamped template file."""
    ...
```

- [ ] **Step 15: Run all new tests**

Run: `pytest test_rp_translator.py -v -k "seed_schema or discover_mig or run_pending or create_mig"`
Expected: all PASS

- [ ] **Step 16: Run all existing tests to verify nothing broke**

Run: `pytest test_rp_translator.py -v`
Expected: all 17 existing tests still PASS

- [ ] **Step 17: Commit**

```bash
git add migrations/ rp_translator.py test_rp_translator.py
git commit -m "feat: add migration infrastructure with state detection and --create-migration CLI"
```

---

### Task 2: Retroactive Migration File

**Files:**
- Modify: `migrations/20251125214500-extract-voice-examples.py` — write the actual migration
- Modify: `rp_translator.py` — remove `_migrate_voice_examples` function

**Interfaces:**
- Consumes: `up(conn)` from migration file, called by `_run_pending_migrations` from Task 1
- Produces: idempotent migration 1 that creates baseline tables and migrates old data

- [ ] **Step 1: Write the migration file**

`migrations/20251125214500-extract-voice-examples.py`:
- `CREATE TABLE IF NOT EXISTS characters (...)` — baseline schema
- `CREATE TABLE IF NOT EXISTS voice_examples (...)`
- Check if old `voice_examples` column exists on characters, and if the voice_examples table has no rows → migrate data

- [ ] **Step 2: Write test for migration 1 idempotency**

```python
def test_migration_1_idempotent_on_clean_db(conn):
    """Running migration 1 on a fresh db creates tables without error."""
    ...

def test_migration_1_migrates_old_format():
    """Old TEXT column data moves to voice_examples table."""
    ...

def test_migration_1_idempotent_on_already_migrated():
    """Running twice doesn't duplicate data."""
    ...
```

- [ ] **Step 3: Remove `_migrate_voice_examples` from rp_translator.py**

Delete the function body (lines 40-72). The `init_db` call to it was already removed in Task 1 Step 12.

- [ ] **Step 4: Run all tests**

Run: `pytest test_rp_translator.py -v`
Expected: all PASS (old migration tests pass via new system, existing test_migration_parses_old_format still works)

- [ ] **Step 5: Commit**

```bash
git add migrations/20251125214500-extract-voice-examples.py rp_translator.py
git commit -m "refactor: extract voice-examples migration into timestamped file"
```

---

### Task 3: History Table Migration + CRUD

**Files:**
- Create: `migrations/TIMESTAMP-add-history-table.py` (use --create-migration to scaffold)
- Modify: `rp_translator.py` — add `save_translation`, `get_translation_history`, `delete_translation`

**Interfaces:**
- Consumes: `_run_pending_migrations` from Task 1 (runs this migration), `conn` from `init_db`
- Produces:
  - `save_translation(conn, character_id: int, original: str, translated: str) -> int` — returns new row id
  - `get_translation_history(conn, limit: int = 50, character_id: int | None = None) -> list[dict]` — returns [{id, character_name, original, translated, created_at}, ...]
  - `delete_translation(conn, id: int) -> bool`

- [ ] **Step 1: Create the migration file**

Use `--create-migration "add-history-table"` to scaffold, then fill in:

```sql
CREATE TABLE IF NOT EXISTS translations (
    id INTEGER PRIMARY KEY,
    character_id INTEGER,
    original_text TEXT NOT NULL,
    translated_text TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE SET NULL
);
```

Note: `ON DELETE SET NULL` — if a character is deleted, history rows stay but character_id becomes null. The UI shows "(deleted character)" when null.

- [ ] **Step 2: Write tests for `save_translation`**

```python
def test_save_translation(conn):
    cid = add_character(conn, "Thrall", "Orc", "Shaman", "", "")
    tid = save_translation(conn, cid, "hello", "Lok'tar!")
    assert tid is not None
    assert tid > 0

def test_save_translation_returns_created_at(conn):
    cid = add_character(conn, "Thrall", "Orc", "Shaman", "", "")
    tid = save_translation(conn, cid, "hi", "hey")
    history = get_translation_history(conn)
    assert len(history) == 1
    assert history[0]["created_at"] is not None  # auto-filled by SQLite
```

- [ ] **Step 3: Implement `save_translation`**

```python
def save_translation(conn, character_id, original, translated):
    cur = conn.execute(
        "INSERT INTO translations (character_id, original_text, translated_text) VALUES (?, ?, ?)",
        (character_id, original, translated),
    )
    conn.commit()
    return cur.lastrowid
```

- [ ] **Step 4: Write tests for `get_translation_history`**

```python
def test_get_translation_history_empty(conn):
    assert get_translation_history(conn) == []

def test_get_translation_history_returns_newest_first(conn):
    cid = add_character(conn, "Thrall", "Orc", "Shaman", "", "")
    save_translation(conn, cid, "first", "one")
    import time; time.sleep(0.1)
    save_translation(conn, cid, "second", "two")
    history = get_translation_history(conn)
    assert len(history) == 2
    assert history[0]["original"] == "second"  # newest first

def test_get_translation_history_limit(conn):
    cid = add_character(conn, "Thrall", "Orc", "Shaman", "", "")
    for i in range(5):
        save_translation(conn, cid, f"msg{i}", f"trans{i}")
    assert len(get_translation_history(conn, limit=3)) == 3

def test_get_translation_history_filter_by_character(conn):
    c1 = add_character(conn, "A", "Orc", "Warrior", "", "")
    c2 = add_character(conn, "B", "Human", "Mage", "", "")
    save_translation(conn, c1, "a", "A")
    save_translation(conn, c2, "b", "B")
    assert len(get_translation_history(conn, character_id=c1)) == 1
    assert get_translation_history(conn, character_id=c1)[0]["original"] == "a"

def test_get_translation_history_includes_character_name(conn):
    cid = add_character(conn, "Thrall", "Orc", "Shaman", "", "")
    save_translation(conn, cid, "hi", "greetings")
    history = get_translation_history(conn)
    assert history[0]["character_name"] == "Thrall"

def test_get_translation_history_handles_deleted_character(conn):
    """When character is deleted, history row stays with NULL character_id."""
    cid = add_character(conn, "Thrall", "Orc", "Shaman", "", "")
    save_translation(conn, cid, "hi", "greetings")
    delete_character(conn, cid)
    history = get_translation_history(conn)
    assert len(history) == 1
    assert history[0]["character_name"] is None
```

- [ ] **Step 5: Implement `get_translation_history`**

JOIN with characters to get name. ORDER BY created_at DESC. Handle NULL character_id (show as None, UI decides what to display).

```python
def get_translation_history(conn, limit=50, character_id=None):
    if character_id:
        rows = conn.execute(
            """SELECT t.id, t.character_id, c.name, t.original_text, t.translated_text, t.created_at
               FROM translations t
               LEFT JOIN characters c ON t.character_id = c.id
               WHERE t.character_id = ?
               ORDER BY t.created_at DESC LIMIT ?""",
            (character_id, limit),
        ).fetchall()
    else:
        rows = conn.execute(
            """SELECT t.id, t.character_id, c.name, t.original_text, t.translated_text, t.created_at
               FROM translations t
               LEFT JOIN characters c ON t.character_id = c.id
               ORDER BY t.created_at DESC LIMIT ?""",
            (limit,),
        ).fetchall()
    return [
        {"id": r[0], "character_id": r[1], "character_name": r[2],
         "original": r[3], "translated": r[4], "created_at": r[5]}
        for r in rows
    ]
```

- [ ] **Step 6: Write test for `delete_translation`**

```python
def test_delete_translation(conn):
    cid = add_character(conn, "Thrall", "Orc", "Shaman", "", "")
    tid = save_translation(conn, cid, "hi", "hey")
    assert delete_translation(conn, tid) is True
    assert delete_translation(conn, 999) is False  # non-existent
```

- [ ] **Step 7: Implement `delete_translation`**

```python
def delete_translation(conn, id):
    cur = conn.execute("DELETE FROM translations WHERE id = ?", (id,))
    conn.commit()
    return cur.rowcount > 0
```

- [ ] **Step 8: Run all tests**

Run: `pytest test_rp_translator.py -v`
Expected: all PASS

- [ ] **Step 9: Commit**

```bash
git add migrations/ rp_translator.py test_rp_translator.py
git commit -m "feat: add translations table migration and CRUD functions"
```

---

### Task 4: History UI

**Files:**
- Modify: `rp_translator.py` — MainWindow._build_ui, _on_translate_done, new history methods

**Interfaces:**
- Consumes: `save_translation`, `get_translation_history`, `delete_translation` from Task 3; `pyperclip.copy`
- Produces: scrollable history listbox in bottom panel, auto-save on translate, click-to-copy, clear button

- [ ] **Step 1: Add history section to `_build_ui`**

Below the "Translated" frame, add a "History" labelframe with:
- A `tk.Listbox` (scrollable, width fills frame, height ~6 rows)
- A scrollbar
- Double-click to copy translated text to clipboard
- "Clear History" button (with confirmation dialog)

Format each row: `[HH:MM] Character Name: original → translated` or truncate long entries.

- [ ] **Step 2: Wire `save_translation` into `_on_translate_done`**

After successful translation (non-error result), call `save_translation(conn, char_id, user_message, result)`. Then call `_refresh_history()`.

- [ ] **Step 3: Wire `_refresh_history`**

Call `get_translation_history(conn, limit=50)`, populate listbox. Called on startup (after UI built) and after each translation.

- [ ] **Step 4: Add double-click handler on listbox**

Get selected row, extract translated text, copy to clipboard via `pyperclip.copy()`. Show brief "Copied!" feedback.

- [ ] **Step 5: Add clear history button**

Confirmation dialog: "Delete all translation history?" If yes, delete all rows and refresh.

- [ ] **Step 6: Manual smoke test**

Launch app, translate something, verify it appears in history, double-click to copy, clear history.

- [ ] **Step 7: Run all tests**

Run: `pytest test_rp_translator.py -v`
Expected: all PASS (UI isn't unit-testable, but CRUD tests cover the data layer)

- [ ] **Step 8: Commit**

```bash
git add rp_translator.py
git commit -m "feat: add history panel with click-to-copy and clear"
```

---

### Task 5: Documentation & Build Config

**Files:**
- Create: `AGENTS.md`
- Modify: `README.md`
- Modify: `.github/workflows/build-exe.yml`

- [ ] **Step 1: Create AGENTS.md**

```markdown
# AGENTS.md

## Database Migrations

Every schema change MUST include a migration file. Run:
```
python rp_translator.py --create-migration "short-description"
```
This scaffolds `migrations/YYYYMMDDHHMMSS-short-description.py` with an `up(conn)` function.

Rules:
- Migrations are timestamped and run in order. Never reorder or rename committed migration files.
- Every `up(conn)` must be idempotent — safe to run on a database that already has the change.
- The `.db` lives alongside the `.exe`. Migrations handle the case where the .exe is upgraded but the .db is from an older version.
- `init_db()` detects current state and backfills `_schema_versions` for databases created before the migration system existed.

## Project Conventions

- Single-file tkinter app (`rp_translator.py`). Split to modules only when a concern hits ~200 lines.
- Tests in `test_rp_translator.py`, run with `pytest`.
- PyInstaller builds via `.github/workflows/build-exe.yml`. When adding data directories, update the `--add-data` flags.
```

- [ ] **Step 2: Update README.md**

Add to "Features" list: `- **Translation history** — scroll past translations, click to re-copy`

Add migration note under "Files":
```
characters.db       — SQLite, auto-created (auto-upgrades when new versions add features)
```

- [ ] **Step 3: Update build-exe.yml**

Add `--add-data` for migrations directory:

```yaml
          pyinstaller `
            --onefile `
            --windowed `
            --name "RP Translator" `
            --add-data "migrations;migrations" `
            --hidden-import pynput.keyboard._win32 `
            --hidden-import pynput.mouse._win32 `
            --hidden-import tkinter.ttk `
            rp_translator.py
```

- [ ] **Step 4: Commit + push**

```bash
git add AGENTS.md README.md .github/workflows/build-exe.yml
git commit -m "docs: add AGENTS.md, update README and build config for migrations"
git push -u origin feat/history-and-migrations
```
