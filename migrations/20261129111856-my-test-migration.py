"""my test migration"""


def up(conn):
    conn.executescript("""
        -- SQL here
    """)
