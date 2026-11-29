from rp_translator import (
    add_character, get_voice_examples, add_voice_example, update_voice_example,
    delete_voice_example, clear_voice_examples,
)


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
