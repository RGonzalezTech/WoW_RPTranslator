# ── Voice Examples CRUD ───────────────────────────────────────────────────────

def get_voice_examples(conn, character_id):
    """Return all voice examples for a character as a list of {id, before, after} dicts."""
    rows = conn.execute(
        "SELECT id, before_text, after_text FROM voice_examples "
        "WHERE character_id = ? ORDER BY id",
        (character_id,),
    ).fetchall()
    return [{"id": r[0], "before": r[1], "after": r[2]} for r in rows]


def add_voice_example(conn, character_id, before, after):
    """Add a voice example row. Returns the new row id."""
    cur = conn.execute(
        "INSERT INTO voice_examples (character_id, before_text, after_text) "
        "VALUES (?, ?, ?)",
        (character_id, before.strip(), after.strip()),
    )
    conn.commit()
    return cur.lastrowid


def update_voice_example(conn, example_id, before, after):
    """Update a voice example by id. Returns True if updated."""
    cur = conn.execute(
        "UPDATE voice_examples SET before_text = ?, after_text = ? WHERE id = ?",
        (before.strip(), after.strip(), example_id),
    )
    conn.commit()
    return cur.rowcount > 0


def delete_voice_example(conn, example_id):
    """Delete a single voice example by id. Returns True if deleted."""
    cur = conn.execute("DELETE FROM voice_examples WHERE id = ?", (example_id,))
    conn.commit()
    return cur.rowcount > 0


def clear_voice_examples(conn, character_id):
    """Delete all voice examples for a character. Returns count deleted."""
    cur = conn.execute(
        "DELETE FROM voice_examples WHERE character_id = ?", (character_id,)
    )
    conn.commit()
    return cur.rowcount
