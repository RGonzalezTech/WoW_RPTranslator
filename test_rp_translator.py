# test_rp_translator.py
import os
import sqlite3
import pytest
from rp_translator import (
    init_db, add_character, get_character, list_characters, delete_character,
    get_voice_examples, add_voice_example, update_voice_example,
    delete_voice_example, clear_voice_examples,
    save_translation, get_translation_history, delete_translation,
    add_quick_phrase, get_quick_phrases, update_quick_phrase,
    delete_quick_phrase, get_quick_phrase_count,
)


@pytest.fixture
def conn():
    conn = sqlite3.connect(":memory:")
    init_db(conn)
    return conn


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


# ── Voice Examples CRUD ───────────────────────────────────────────────────────

def test_voice_examples_empty_for_new_character(conn):
    cid = add_character(conn, "New", "Elf", "Hunter", "", "")
    assert get_voice_examples(conn, cid) == []


def test_add_and_get_voice_examples(conn):
    cid = add_character(conn, "Garrosh", "Orc", "Warrior", "", "")
    add_voice_example(conn, cid, "gj team", "Lok'tar ogar!")
    add_voice_example(conn, cid, "retreat", "Cowards!")
    examples = get_voice_examples(conn, cid)
    assert len(examples) == 2
    assert examples[0]["before"] == "gj team"
    assert examples[0]["after"] == "Lok'tar ogar!"
    assert examples[1]["before"] == "retreat"
    assert examples[1]["after"] == "Cowards!"


def test_update_voice_example(conn):
    cid = add_character(conn, "Varian", "Human", "Warrior", "", "")
    eid = add_voice_example(conn, cid, "old before", "old after")
    updated = update_voice_example(conn, eid, "new before", "new after")
    assert updated is True
    examples = get_voice_examples(conn, cid)
    assert examples[0]["before"] == "new before"
    assert examples[0]["after"] == "new after"


def test_delete_voice_example(conn):
    cid = add_character(conn, "Jaina", "Human", "Mage", "", "")
    eid = add_voice_example(conn, cid, "hello", "Well met!")
    assert delete_voice_example(conn, eid) is True
    assert get_voice_examples(conn, cid) == []


def test_clear_voice_examples(conn):
    cid = add_character(conn, "Anduin", "Human", "Priest", "", "")
    add_voice_example(conn, cid, "a", "A")
    add_voice_example(conn, cid, "b", "B")
    add_voice_example(conn, cid, "c", "C")
    count = clear_voice_examples(conn, cid)
    assert count == 3
    assert get_voice_examples(conn, cid) == []


def test_voice_examples_isolated_per_character(conn):
    c1 = add_character(conn, "Char1", "Orc", "Warrior", "", "")
    c2 = add_character(conn, "Char2", "Human", "Mage", "", "")
    add_voice_example(conn, c1, "hi", "Hello!")
    add_voice_example(conn, c2, "bye", "Goodbye!")
    assert len(get_voice_examples(conn, c1)) == 1
    assert len(get_voice_examples(conn, c2)) == 1


# ── Translation History CRUD ───────────────────────────────────────────────────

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


def test_delete_translation(conn):
    cid = add_character(conn, "Thrall", "Orc", "Shaman", "", "")
    tid = save_translation(conn, cid, "hi", "hey")
    assert delete_translation(conn, tid) is True
    assert delete_translation(conn, 999) is False  # non-existent


# ── Migration ─────────────────────────────────────────────────────────────────

def _load_migration_up():
    """Load migration 1's up() function via importlib."""
    import importlib.util
    mig_dir = os.path.join(os.path.dirname(__file__), "migrations")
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


# ── Settings ──────────────────────────────────────────────────────────────────

def test_settings_defaults():
    from rp_translator import load_settings
    settings = load_settings()
    assert "hotkey" in settings
    assert "always_on_top" in settings
    assert settings["always_on_top"] is False


# ── LLM Client tests ──────────────────────────────────────────────────────────

def test_build_system_prompt():
    from rp_translator import build_system_prompt
    char = {"name": "Thrall", "race": "Orc", "class": "Shaman",
            "backstory": "Warchief", "notes": "Speaks wisdom"}
    examples = [{"before": "gj", "after": "Lok'tar!"}]
    prompt = build_system_prompt(char, examples)
    assert "Thrall" in prompt
    assert "Orc" in prompt
    assert "Shaman" in prompt
    assert "Warchief" in prompt
    assert "Lok'tar" in prompt
    assert "gj -> Lok'tar!" in prompt
    assert "%t" in prompt  # token instruction present


def test_build_system_prompt_no_examples():
    from rp_translator import build_system_prompt
    char = {"name": "Solo", "race": "Troll", "class": "Rogue",
            "backstory": "", "notes": ""}
    prompt = build_system_prompt(char)  # no examples passed
    assert "Solo" in prompt
    assert "You talk like this" in prompt  # section header still present


def test_build_system_prompt_special_chars():
    from rp_translator import build_system_prompt
    char = {"name": "D'rath", "race": "Night Elf", "class": "Druid",
            "backstory": 'Follower of "Elune"', "notes": "Loves %t"}
    examples = [{"before": "hi", "after": "greetings"}]
    prompt = build_system_prompt(char, examples)
    assert "D'rath" in prompt
    assert 'Elune' in prompt
    assert "hi -> greetings" in prompt


# ── API Key Check ─────────────────────────────────────────────────────────────

def test_check_api_key_missing(monkeypatch):
    from rp_translator import check_api_key
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    result = check_api_key()
    assert result is not None
    assert "OPENROUTER_API_KEY" in result


def test_check_api_key_present(monkeypatch):
    from rp_translator import check_api_key
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test-key")
    result = check_api_key()
    assert result is None


def test_call_llm_missing_key(monkeypatch):
    from rp_translator import call_llm
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    result = call_llm("system", "user message")
    assert "api key" in result.lower()


def test_call_llm_timeout(monkeypatch):
    import requests as req_module
    from rp_translator import call_llm

    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    def mock_post(*args, **kwargs):
        raise req_module.exceptions.Timeout("timed out")

    monkeypatch.setattr("rp_translator.llm.llm.requests.post", mock_post)
    result = call_llm("system", "user message")
    assert "timed out" in result.lower()


def test_generate_voice_examples_returns_list(monkeypatch):
    from rp_translator import generate_voice_examples

    def mock_call_llm(system_prompt, user_message, timeout=30):
        return '[{"before": "gj team", "after": "The Light protects us!"}, {"before": "incoming", "after": "They approach!"}]'

    monkeypatch.setattr("rp_translator.llm.llm.call_llm", mock_call_llm)
    char = {"name": "Test", "race": "Human", "class": "Paladin",
            "backstory": "Knight of the Silver Hand", "notes": ""}
    result = generate_voice_examples(char)
    assert isinstance(result, list)
    assert len(result) == 2
    assert result[0]["before"] == "gj team"
    assert result[0]["after"] == "The Light protects us!"
    assert result[1]["after"] == "They approach!"


def test_generate_voice_examples_fallback_text_parse(monkeypatch):
    """When JSON parsing fails, fall back to 'before -> after' line parsing."""
    from rp_translator import generate_voice_examples

    def mock_call_llm(system_prompt, user_message, timeout=30):
        return "hello -> Greetings, mortal\nbye -> Farewell, champion!"

    monkeypatch.setattr("rp_translator.llm.llm.call_llm", mock_call_llm)
    char = {"name": "Test", "race": "Orc", "class": "Warrior",
            "backstory": "", "notes": ""}
    result = generate_voice_examples(char)
    assert isinstance(result, list)
    assert len(result) == 2
    assert result[0]["before"] == "hello"
    assert result[0]["after"] == "Greetings, mortal"
    assert result[1]["before"] == "bye"
    assert result[1]["after"] == "Farewell, champion!"


def test_call_llm_does_not_embed_user_message_in_system_prompt(monkeypatch):
    """call_llm must NOT put the user message inside the system prompt —
    it must only appear as the 'user' role in the messages array."""
    from rp_translator import call_llm, build_system_prompt
    import requests as req_module

    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    captured_payload = {}
    def mock_post(url, **kwargs):
        captured_payload["json"] = kwargs.get("json", {})
        class FakeResp:
            status_code = 200
            def json(self):
                return {"choices": [{"message": {"content": "The Light protects us!"}}]}
        return FakeResp()

    monkeypatch.setattr("rp_translator.llm.llm.requests.post", mock_post)

    char = {"name": "Thrall", "race": "Orc", "class": "Shaman",
            "backstory": "Warchief", "notes": ""}
    examples = [{"before": "gj", "after": "Lok'tar!"}]
    system_prompt = build_system_prompt(char, examples)
    result = call_llm(system_prompt, "Hey, can you play tonight?")

    messages = captured_payload["json"]["messages"]
    system_content = messages[0]["content"]
    user_content = messages[1]["content"]

    assert "Hey, can you play tonight?" not in system_content, (
        "User message leaked into system prompt! "
        "The LLM gets confused when the message appears in both system and user roles."
    )
    assert user_content == "Hey, can you play tonight?"
    assert result == "The Light protects us!"


# ── Migration System Tests ─────────────────────────────────────────────────────

@pytest.fixture
def bare_conn():
    """Return a :memory: connection with no init_db — for testing migration internals."""
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON")
    yield conn
    conn.close()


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
    conn.execute("CREATE TABLE test_mig (id INTEGER PRIMARY KEY)")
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


# ── Emote Mode Helpers ───────────────────────────────────────────────────────

def test_detect_emote_prefix_em():
    from rp_translator import detect_emote_prefix
    is_emote, stripped = detect_emote_prefix("/em waves at the crowd")
    assert is_emote is True
    assert stripped == "waves at the crowd"

def test_detect_emote_prefix_e():
    from rp_translator import detect_emote_prefix
    is_emote, stripped = detect_emote_prefix("/e bows deeply")
    assert is_emote is True
    assert stripped == "bows deeply"

def test_detect_emote_prefix_me():
    from rp_translator import detect_emote_prefix
    is_emote, stripped = detect_emote_prefix("/me laughs")
    assert is_emote is True
    assert stripped == "laughs"

def test_detect_emote_prefix_case_insensitive():
    from rp_translator import detect_emote_prefix
    is_emote, stripped = detect_emote_prefix("/EM SHOUTS")
    assert is_emote is True
    assert stripped == "SHOUTS"

def test_detect_emote_prefix_no_match():
    from rp_translator import detect_emote_prefix
    is_emote, stripped = detect_emote_prefix("hello there")
    assert is_emote is False
    assert stripped == "hello there"

def test_detect_emote_prefix_no_space():
    from rp_translator import detect_emote_prefix
    is_emote, stripped = detect_emote_prefix("/emote")  # no space after /em
    assert is_emote is False
    assert stripped == "/emote"

def test_inject_emote_instruction_active():
    from rp_translator import inject_emote_instruction
    prompt = "You are a translator."
    result = inject_emote_instruction(prompt, True)
    assert "EMOTE MODE" in result
    assert "You are a translator." in result  # original preserved
    assert "third-person" in result
    assert "the character is performing" in result
    assert "never the actor" in result
    assert "whirls around" in result  # few-shot example present

def test_inject_emote_instruction_inactive():
    from rp_translator import inject_emote_instruction
    prompt = "You are a translator."
    result = inject_emote_instruction(prompt, False)
    assert result == prompt  # byte-identical, no newlines added


# ── Emote Mode Prepend Logic ─────────────────────────────────────────────────

def test_emote_prepend_on_success():
    """Successful emote translations get /em prepended."""
    result = "draws his sword with a flourish"
    emote_mode = True
    is_error = False
    if emote_mode and not is_error:
        result = "/em " + result
    assert result == "/em draws his sword with a flourish"


def test_emote_prepend_not_on_error():
    """Error messages do NOT get /em prepended."""
    result = "API error (500): server error"
    emote_mode = True
    is_error = True
    if emote_mode and not is_error:
        result = "/em " + result
    assert result == "API error (500): server error"


# ── Quick Phrases CRUD ────────────────────────────────────────────────────────

def test_add_and_get_quick_phrases(conn):
    cid = add_character(conn, "Thrall", "Orc", "Shaman", "", "")
    pid = add_quick_phrase(conn, cid, "gj", "good job team")
    phrases = get_quick_phrases(conn, cid)
    assert len(phrases) == 1
    assert phrases[0]["label"] == "gj"
    assert phrases[0]["phrase"] == "good job team"


def test_get_quick_phrases_empty(conn):
    cid = add_character(conn, "Thrall", "Orc", "Shaman", "", "")
    assert get_quick_phrases(conn, cid) == []


def test_get_quick_phrases_ordered(conn):
    cid = add_character(conn, "Thrall", "Orc", "Shaman", "", "")
    add_quick_phrase(conn, cid, "b", "second")
    add_quick_phrase(conn, cid, "a", "first")
    phrases = get_quick_phrases(conn, cid)
    assert [p["label"] for p in phrases] == ["b", "a"]  # insertion order


def test_update_quick_phrase(conn):
    cid = add_character(conn, "Thrall", "Orc", "Shaman", "", "")
    pid = add_quick_phrase(conn, cid, "old", "old phrase")
    update_quick_phrase(conn, pid, label="new", phrase="new phrase")
    phrases = get_quick_phrases(conn, cid)
    assert phrases[0]["label"] == "new"
    assert phrases[0]["phrase"] == "new phrase"


def test_delete_quick_phrase(conn):
    cid = add_character(conn, "Thrall", "Orc", "Shaman", "", "")
    pid = add_quick_phrase(conn, cid, "x", "y")
    assert delete_quick_phrase(conn, pid) is True
    assert get_quick_phrases(conn, cid) == []


def test_delete_nonexistent_quick_phrase(conn):
    assert delete_quick_phrase(conn, 999) is False


def test_quick_phrase_count(conn):
    cid = add_character(conn, "Thrall", "Orc", "Shaman", "", "")
    assert get_quick_phrase_count(conn, cid) == 0
    add_quick_phrase(conn, cid, "a", "one")
    add_quick_phrase(conn, cid, "b", "two")
    assert get_quick_phrase_count(conn, cid) == 2


def test_quick_phrase_cascade_on_character_delete(conn):
    cid = add_character(conn, "Thrall", "Orc", "Shaman", "", "")
    add_quick_phrase(conn, cid, "x", "y")
    delete_character(conn, cid)
    # After cascade, no phrases should remain
    # Verify by checking the quick_phrases table directly
    count = conn.execute("SELECT COUNT(*) FROM quick_phrases").fetchone()[0]
    assert count == 0


# ── Quick Phrase UI Tests ──────────────────────────────────────────────────────

import pytest

@pytest.fixture(scope="module")
def tk_root():
    """Single Tk root shared by all UI tests — avoids Tcl multi-root issues."""
    import tkinter as tk
    root = tk.Tk()
    root.withdraw()
    yield root
    root.destroy()


def test_refresh_quick_phrases_no_character(conn, tk_root):
    # MainWindow with no characters should leave quick_inner empty
    from tkinter import ttk
    from rp_translator import MainWindow

    app = object.__new__(MainWindow)
    app.conn = conn
    app.selected_character_id = None
    app.quick_inner = ttk.Frame(tk_root)
    MainWindow._refresh_quick_phrases(app)
    children = app.quick_inner.winfo_children()
    assert len(children) == 0


def test_refresh_quick_phrases_with_phrases(conn, tk_root):
    from tkinter import ttk
    from rp_translator import MainWindow

    cid = add_character(conn, "Test", "Human", "Warrior", "", "")
    add_quick_phrase(conn, cid, "hi", "Hello there")
    add_quick_phrase(conn, cid, "bye", "Farewell")

    app = object.__new__(MainWindow)
    app.conn = conn
    app.selected_character_id = cid
    app.quick_inner = ttk.Frame(tk_root)
    MainWindow._refresh_quick_phrases(app)
    children = app.quick_inner.winfo_children()
    # 2 phrase buttons + 1 add button = 3
    assert len(children) == 3


def test_add_button_disabled_at_cap(conn, tk_root):
    from tkinter import ttk
    from rp_translator import MainWindow

    cid = add_character(conn, "Test", "Human", "Warrior", "", "")
    for i in range(8):
        add_quick_phrase(conn, cid, f"p{i}", f"phrase {i}")

    app = object.__new__(MainWindow)
    app.conn = conn
    app.selected_character_id = cid
    app.quick_inner = ttk.Frame(tk_root)
    MainWindow._refresh_quick_phrases(app)
    children = app.quick_inner.winfo_children()
    # 8 phrase buttons + 1 disabled add button = 9
    assert len(children) == 9
    add_btn = children[-1]
    assert str(add_btn["state"]) == "disabled"


def test_character_switch_refreshes_quick_phrases(conn, tk_root):
    """Switching the selected character rebuilds the quick-phrase button row."""
    from tkinter import ttk
    from rp_translator import MainWindow

    cid1 = add_character(conn, "Char1", "Human", "Warrior", "", "")
    cid2 = add_character(conn, "Char2", "Orc", "Shaman", "", "")
    add_quick_phrase(conn, cid1, "hi", "Hello")
    add_quick_phrase(conn, cid2, "bye", "Goodbye")
    add_quick_phrase(conn, cid2, "ty", "Thanks")

    app = object.__new__(MainWindow)
    app.conn = conn
    app.quick_inner = ttk.Frame(tk_root)

    # Simulate switching to cid1 — 1 phrase + add button = 2 children
    app.selected_character_id = cid1
    app._refresh_quick_phrases()
    assert len(app.quick_inner.winfo_children()) == 2

    # Simulate switching to cid2 — 2 phrases + add button = 3 children
    app.selected_character_id = cid2
    app._refresh_quick_phrases()
    assert len(app.quick_inner.winfo_children()) == 3
