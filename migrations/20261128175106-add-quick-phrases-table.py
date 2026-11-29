"""add-quick-phrases-table"""


def up(conn):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS quick_phrases (
            id INTEGER PRIMARY KEY,
            character_id INTEGER NOT NULL,
            label TEXT NOT NULL,
            phrase TEXT NOT NULL,
            sort_order INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE CASCADE
        );
    """)
