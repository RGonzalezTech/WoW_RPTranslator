# ── Translation History CRUD ──────────────────────────────────────────────────

def save_translation(conn, character_id, original, translated):
    """Insert a translation history row. Returns the new row id."""
    cur = conn.execute(
        "INSERT INTO translations (character_id, original_text, translated_text) "
        "VALUES (?, ?, ?)",
        (character_id, original, translated),
    )
    conn.commit()
    return cur.lastrowid


def get_translation_history(conn, limit=50, character_id=None):
    """Return translation history rows, newest first.

    Each dict: id, character_id, character_name, original, translated, created_at.
    LEFT JOINs characters to get the name; name is None if character deleted.
    """
    if character_id is not None:
        rows = conn.execute(
            """SELECT t.id, t.character_id, c.name, t.original_text, t.translated_text, t.created_at
               FROM translations t
               LEFT JOIN characters c ON t.character_id = c.id
               WHERE t.character_id = ?
               ORDER BY t.created_at DESC, t.id DESC LIMIT ?""",
            (character_id, limit),
        ).fetchall()
    else:
        rows = conn.execute(
            """SELECT t.id, t.character_id, c.name, t.original_text, t.translated_text, t.created_at
               FROM translations t
               LEFT JOIN characters c ON t.character_id = c.id
               ORDER BY t.created_at DESC, t.id DESC LIMIT ?""",
            (limit,),
        ).fetchall()
    return [
        {
            "id": r[0],
            "character_id": r[1],
            "character_name": r[2],
            "original": r[3],
            "translated": r[4],
            "created_at": r[5],
        }
        for r in rows
    ]


def delete_translation(conn, id):
    """Delete a translation history row by id. Returns True if deleted."""
    cur = conn.execute("DELETE FROM translations WHERE id = ?", (id,))
    conn.commit()
    return cur.rowcount > 0
