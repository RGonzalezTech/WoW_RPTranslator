import time
from rp_translator import (
    add_character, delete_character,
    save_translation, get_translation_history, delete_translation,
)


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
