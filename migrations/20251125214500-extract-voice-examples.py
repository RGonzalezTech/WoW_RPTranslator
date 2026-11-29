"""Extract old voice_examples TEXT column into the voice_examples table."""


def up(conn):
    # 1. Create baseline tables (idempotent — IF NOT EXISTS)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS characters (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            race TEXT NOT NULL,
            class TEXT NOT NULL,
            backstory TEXT DEFAULT '',
            notes TEXT DEFAULT ''
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS voice_examples (
            id INTEGER PRIMARY KEY,
            character_id INTEGER NOT NULL,
            before_text TEXT NOT NULL,
            after_text TEXT NOT NULL,
            FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE CASCADE
        )
    """)

    # 2. Check if old voice_examples column exists on characters
    cols = [r[1] for r in conn.execute("PRAGMA table_info(characters)").fetchall()]
    if "voice_examples" not in cols:
        conn.commit()
        return

    # 3. Check if migration already ran (any rows in voice_examples table)
    already = conn.execute(
        "SELECT COUNT(*) FROM voice_examples"
    ).fetchone()[0]
    if already > 0:
        conn.commit()
        return

    # 4. Migrate old 'before -> after' lines into the new table
    rows = conn.execute(
        "SELECT id, voice_examples FROM characters WHERE voice_examples != ''"
    ).fetchall()
    if not rows:
        conn.commit()
        return

    for char_id, text in rows:
        for line in text.strip().split("\n"):
            line = line.strip()
            if not line:
                continue
            if " -> " in line:
                before, after = line.split(" -> ", 1)
                conn.execute(
                    "INSERT INTO voice_examples (character_id, before_text, after_text)"
                    " VALUES (?, ?, ?)",
                    (char_id, before.strip(), after.strip()),
                )
    conn.commit()
