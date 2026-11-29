from rp_translator import (
    add_character, delete_character,
    add_quick_phrase, get_quick_phrases, update_quick_phrase,
    delete_quick_phrase, get_quick_phrase_count,
)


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
