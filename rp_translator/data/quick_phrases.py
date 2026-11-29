"""RP Translator — rewrite messages in your WoW character's voice."""


def add_quick_phrase(conn, character_id, label, phrase):
    cur = conn.execute(
        "INSERT INTO quick_phrases (character_id, label, phrase) VALUES (?, ?, ?)",
        (character_id, label.strip(), phrase.strip()),
    )
    conn.commit()
    return cur.lastrowid


def get_quick_phrases(conn, character_id):
    rows = conn.execute(
        "SELECT id, character_id, label, phrase, sort_order "
        "FROM quick_phrases WHERE character_id = ? ORDER BY sort_order, id",
        (character_id,),
    ).fetchall()
    return [
        {"id": r[0], "character_id": r[1], "label": r[2],
         "phrase": r[3], "sort_order": r[4]}
        for r in rows
    ]


def update_quick_phrase(conn, id, **fields):
    allowed = {"label", "phrase", "sort_order"}
    sets = []
    values = []
    for k, v in fields.items():
        if k in allowed:
            sets.append(f"{k} = ?")
            values.append(v)
    if not sets:
        return False
    values.append(id)
    cur = conn.execute(
        f"UPDATE quick_phrases SET {', '.join(sets)} WHERE id = ?", values
    )
    conn.commit()
    return cur.rowcount > 0


def delete_quick_phrase(conn, id):
    cur = conn.execute("DELETE FROM quick_phrases WHERE id = ?", (id,))
    conn.commit()
    return cur.rowcount > 0


def get_quick_phrase_count(conn, character_id):
    row = conn.execute(
        "SELECT COUNT(*) FROM quick_phrases WHERE character_id = ?",
        (character_id,),
    ).fetchone()
    return row[0]
