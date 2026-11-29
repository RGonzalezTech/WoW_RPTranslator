import os
from unittest.mock import patch
from rp_translator import (
    init_db, add_character, get_character, list_characters, update_character,
    delete_character, get_voice_examples, add_voice_example,
    _seed_schema_versions, _discover_migrations, _run_pending_migrations,
    _create_migration_template,
)


# ── Character CRUD ────────────────────────────────────────────────────────────

def test_add_and_get_character(conn):
    cid = add_character(conn, "Thrall", "Orc", "Shaman",
                        "Warchief", "Speaks in proverbs")
    char = get_character(conn, cid)
    assert char["name"] == "Thrall"
    assert char["race"] == "Orc"
    assert "voice_examples" not in char  # no longer a column


def test_list_characters_empty(conn):
    assert list_characters(conn) == []


def test_list_characters(conn):
    add_character(conn, "A", "Human", "Warrior", "", "")
    add_character(conn, "B", "Elf", "Mage", "", "")
    chars = list_characters(conn)
    assert len(chars) == 2


def test_update_character(conn):
    cid = add_character(conn, "Old", "Orc", "Rogue", "", "")
    from rp_translator import update_character
    update_character(conn, cid, name="New")
    assert get_character(conn, cid)["name"] == "New"


def test_delete_character(conn):
    cid = add_character(conn, "ToDelete", "Troll", "Priest", "", "")
    assert delete_character(conn, cid) is True
    assert get_character(conn, cid) is None


def test_delete_character_cascades_voice_examples(conn):
    """Voice examples are deleted when the character is deleted (ON DELETE CASCADE)."""
    cid = add_character(conn, "Cascade", "Human", "Mage", "", "")
    add_voice_example(conn, cid, "hello", "Greetings!")
    add_voice_example(conn, cid, "bye", "Farewell!")
    assert len(get_voice_examples(conn, cid)) == 2
    delete_character(conn, cid)
    assert get_voice_examples(conn, cid) == []


# ── Migration ─────────────────────────────────────────────────────────────────

def _load_migration_up():
    """Load migration 1's up() function via importlib."""
    import importlib.util
    mig_dir = os.path.join(os.path.dirname(__file__), "..", "..", "migrations")
    mig_path = os.path.join(mig_dir, "20251125214500-extract-voice-examples.py")
    spec = importlib.util.spec_from_file_location("mig_extract_voice", mig_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.up


def test_migration_parses_old_format(bare_conn):
    """Migration should parse old 'before -> after' lines into the new table."""
    conn = bare_conn
    # Simulate old-state: characters table WITH voice_examples column
    conn.execute("""
        CREATE TABLE characters (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            race TEXT NOT NULL,
            class TEXT NOT NULL,
            voice_examples TEXT DEFAULT ''
        )
    """)
    conn.execute(
        "INSERT INTO characters (name, race, class, voice_examples) "
        "VALUES ('OldChar', 'Troll', 'Shaman', 'gj -> Lok''tar!\nhey -> Greetings')"
    )
    conn.commit()

    up = _load_migration_up()
    up(conn)

    char_id = conn.execute("SELECT id FROM characters WHERE name='OldChar'").fetchone()[0]
    examples = get_voice_examples(conn, char_id)
    assert len(examples) == 2
    assert examples[0]["before"] == "gj"
    assert examples[0]["after"] == "Lok'tar!"
    assert examples[1]["before"] == "hey"
    assert examples[1]["after"] == "Greetings"


def test_migration_1_idempotent_on_clean_db(bare_conn):
    """Running migration 1 on a fresh :memory: db twice — no errors."""
    conn = bare_conn
    up = _load_migration_up()

    # First run creates tables
    up(conn)
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()]
    assert "characters" in tables
    assert "voice_examples" in tables

    # Second run should be idempotent — no errors
    up(conn)
    # Tables still exist
    tables2 = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()]
    assert "characters" in tables2
    assert "voice_examples" in tables2


def test_migration_1_migrates_old_format(bare_conn):
    """Old TEXT column data moves to voice_examples table."""
    conn = bare_conn
    # Simulate old-state schema
    conn.execute("""
        CREATE TABLE characters (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            race TEXT NOT NULL,
            class TEXT NOT NULL,
            voice_examples TEXT DEFAULT ''
        )
    """)
    conn.execute(
        "INSERT INTO characters (name, race, class, voice_examples) "
        "VALUES ('Thrall', 'Orc', 'Shaman', 'gj -> Lok''tar!\nincoming -> They approach!')"
    )
    conn.commit()

    up = _load_migration_up()
    up(conn)

    char_id = conn.execute("SELECT id FROM characters WHERE name='Thrall'").fetchone()[0]
    examples = get_voice_examples(conn, char_id)
    assert len(examples) == 2
    assert examples[0]["before"] == "gj"
    assert examples[0]["after"] == "Lok'tar!"
    assert examples[1]["before"] == "incoming"
    assert examples[1]["after"] == "They approach!"


def test_migration_1_idempotent_on_already_migrated(bare_conn):
    """Running migration twice does NOT duplicate rows."""
    conn = bare_conn
    # Simulate old-state schema
    conn.execute("""
        CREATE TABLE characters (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            race TEXT NOT NULL,
            class TEXT NOT NULL,
            voice_examples TEXT DEFAULT ''
        )
    """)
    conn.execute(
        "INSERT INTO characters (name, race, class, voice_examples) "
        "VALUES ('Jaina', 'Human', 'Mage', 'hello -> Well met!')"
    )
    conn.commit()

    up = _load_migration_up()

    # First run migrates the data
    up(conn)
    char_id = conn.execute("SELECT id FROM characters WHERE name='Jaina'").fetchone()[0]
    examples = get_voice_examples(conn, char_id)
    assert len(examples) == 1

    # Second run must NOT duplicate
    up(conn)
    examples2 = get_voice_examples(conn, char_id)
    assert len(examples2) == 1
    assert examples2[0]["before"] == "hello"
    assert examples2[0]["after"] == "Well met!"


# ── Migration System Tests ─────────────────────────────────────────────────────

def test_seed_schema_versions_state_c_already_migrated(bare_conn):
    """If voice_examples table exists but _schema_versions is empty, backfill migration 1."""
    conn = bare_conn
    # Setup: create tables as current release does (characters + voice_examples)
    conn.execute("CREATE TABLE characters (id INTEGER PRIMARY KEY, name TEXT, voice_examples TEXT DEFAULT '')")
    conn.execute("CREATE TABLE voice_examples (id INTEGER PRIMARY KEY, character_id INTEGER)")
    # No _schema_versions table yet — _seed_schema_versions must create it
    from rp_translator import _seed_schema_versions
    _seed_schema_versions(conn)
    rows = conn.execute("SELECT filename FROM _schema_versions").fetchall()
    assert len(rows) == 1
    assert "extract-voice-examples" in rows[0][0]


def test_seed_schema_versions_state_a_fresh_install(bare_conn):
    """Fresh install: no tables, _schema_versions stays empty, migrations will run."""
    conn = bare_conn
    # Only create _schema_versions table (as init_db would)
    conn.execute("CREATE TABLE IF NOT EXISTS _schema_versions (filename TEXT PRIMARY KEY)")
    from rp_translator import _seed_schema_versions
    _seed_schema_versions(conn)
    rows = conn.execute("SELECT filename FROM _schema_versions").fetchall()
    assert rows == []  # nothing backfilled, migrations will handle it


def test_seed_schema_versions_state_b_old_column(bare_conn):
    """Pre-migration: characters table exists with voice_examples column, no separate table."""
    conn = bare_conn
    conn.execute("CREATE TABLE characters (id INTEGER PRIMARY KEY, name TEXT, voice_examples TEXT DEFAULT '')")
    # voice_examples table does NOT exist
    from rp_translator import _seed_schema_versions
    _seed_schema_versions(conn)
    rows = conn.execute("SELECT filename FROM _schema_versions").fetchall()
    assert rows == []  # not backfilled — migration 1 will run and handle it


def test_discover_migrations_empty_dir(tmp_path):
    """Returns empty list when migrations dir has no .py files."""
    from unittest.mock import patch
    from rp_translator import _discover_migrations
    empty_dir = tmp_path / "migrations"
    empty_dir.mkdir()
    with patch("rp_translator.data.database._app_dir", return_value=str(tmp_path)):
        result = _discover_migrations()
    assert result == []


def test_discover_migrations_sorts_by_filename(tmp_path):
    """Filenames are sorted (timestamp order)."""
    from unittest.mock import patch
    from rp_translator import _discover_migrations
    mig_dir = tmp_path / "migrations"
    mig_dir.mkdir()
    (mig_dir / "20251202000000-beta.py").write_text("")
    (mig_dir / "20251201000000-alpha.py").write_text("")
    (mig_dir / "__init__.py").write_text("")
    with patch("rp_translator.data.database._app_dir", return_value=str(tmp_path)):
        result = _discover_migrations()
    # Should be sorted, __init__ excluded
    assert len(result) == 2
    assert result[0][0] == "20251201000000-alpha.py"
    assert result[1][0] == "20251202000000-beta.py"


def test_discover_migrations_missing_dir(tmp_path):
    """Returns empty list when directory doesn't exist."""
    from unittest.mock import patch
    from rp_translator import _discover_migrations
    with patch("rp_translator.data.database._app_dir", return_value=str(tmp_path)):
        result = _discover_migrations()
    assert result == []


def test_run_pending_migrations_runs_unapplied(bare_conn, tmp_path):
    """Unapplied migration file gets imported and executed."""
    from unittest.mock import patch
    from rp_translator import _run_pending_migrations

    mig_dir = tmp_path / "migrations"
    mig_dir.mkdir()
    mig_file = mig_dir / "20251201000000-test-migration.py"
    mig_file.write_text("""
def up(conn):
    conn.execute(\"CREATE TABLE test_mig (id INTEGER PRIMARY KEY)\")
""")

    with patch("rp_translator.data.database._discover_migrations", return_value=[
        ("20251201000000-test-migration.py", str(mig_file)),
    ]):
        _run_pending_migrations(bare_conn)

    tables = [r[0] for r in bare_conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()]
    assert "test_mig" in tables
    # Verify recorded in _schema_versions
    assert bare_conn.execute(
        "SELECT COUNT(*) FROM _schema_versions WHERE filename='20251201000000-test-migration.py'"
    ).fetchone()[0] == 1


def test_run_pending_migrations_skips_applied(bare_conn, tmp_path):
    """Already-applied migrations are not re-executed."""
    from unittest.mock import patch
    from rp_translator import _run_pending_migrations

    # Pre-create _schema_versions table and insert a row for the migration
    bare_conn.execute(
        "CREATE TABLE IF NOT EXISTS _schema_versions (filename TEXT PRIMARY KEY)"
    )
    bare_conn.execute(
        "INSERT INTO _schema_versions (filename) VALUES ('20251201000000-test-migration.py')"
    )
    bare_conn.commit()

    side_effect_file = tmp_path / "executed"
    mig_dir = tmp_path / "migrations"
    mig_dir.mkdir()
    mig_file = mig_dir / "20251201000000-test-migration.py"
    mig_file.write_text(f"def up(conn):\n    open(r'{side_effect_file}', 'w').write('ran')\n")

    with patch("rp_translator.data.database._discover_migrations", return_value=[
        ("20251201000000-test-migration.py", str(mig_file)),
    ]):
        _run_pending_migrations(bare_conn)

    # Should NOT have executed — file not written
    assert not side_effect_file.exists()


def test_create_migration_creates_file(tmp_path):
    """Running --create-migration generates a timestamped template file."""
    from unittest.mock import patch
    from rp_translator import _create_migration_template

    with patch("rp_translator.data.database._app_dir", return_value=str(tmp_path)):
        path = _create_migration_template("add-character-notes")

    assert path.endswith("add-character-notes.py")
    assert "migrations" in path
    assert os.path.exists(path)

    content = open(path).read()
    assert "def up(conn):" in content
    assert "conn.executescript" in content


def test_create_migration_template_contents(tmp_path):
    """Template includes docstring based on description."""
    from unittest.mock import patch
    from rp_translator import _create_migration_template

    desc = "my test migration"
    with patch("rp_translator.data.database._app_dir", return_value=str(tmp_path)):
        path = _create_migration_template(desc)

    assert os.path.exists(path)
    content = open(path).read()
    assert '"""my test migration"""' in content
    assert "def up(conn):" in content


def test_create_migration_creates_dir_if_missing(tmp_path):
    """_create_migration_template creates the migrations/ directory if needed."""
    from unittest.mock import patch
    from rp_translator import _create_migration_template

    with patch("rp_translator.data.database._app_dir", return_value=str(tmp_path)):
        path = _create_migration_template("test")

    mig_dir = os.path.join(str(tmp_path), "migrations")
    assert os.path.isdir(mig_dir)
    assert os.path.exists(path)
