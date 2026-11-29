import sqlite3
import pytest
from rp_translator import init_db


@pytest.fixture
def conn():
    conn = sqlite3.connect(":memory:")
    init_db(conn)
    return conn


@pytest.fixture
def bare_conn():
    """Return a :memory: connection with no init_db — for testing migration internals."""
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON")
    yield conn
    conn.close()


@pytest.fixture(scope="module")
def tk_root():
    """Single Tk root shared by all UI tests — avoids Tcl multi-root issues."""
    import tkinter as tk
    root = tk.Tk()
    root.withdraw()
    yield root
    root.destroy()
