from tkinter import ttk
from rp_translator import MainWindow, add_character, add_quick_phrase


def test_refresh_quick_phrases_no_character(conn, tk_root):
    # MainWindow with no characters should leave quick_inner empty
    app = object.__new__(MainWindow)
    app.conn = conn
    app.selected_character_id = None
    app.quick_inner = ttk.Frame(tk_root)
    MainWindow._refresh_quick_phrases(app)
    children = app.quick_inner.winfo_children()
    assert len(children) == 0


def test_refresh_quick_phrases_with_phrases(conn, tk_root):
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
