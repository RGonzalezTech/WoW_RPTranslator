"""RP Translator — entry point."""

import argparse
import sqlite3
import sys
import tkinter as tk

from database import _create_migration_template, _db_path, init_db
from dialogs import _show_api_key_error_dialog
from main_window import MainWindow
from settings_api import check_api_key


def main():
    # Check API key before anything else — show a dialog if missing.
    error = check_api_key()
    if error:
        # Quick root for the dialog to attach to
        root = tk.Tk()
        root.withdraw()
        _show_api_key_error_dialog(error)
        root.destroy()
        return

    try:
        conn = sqlite3.connect(_db_path())
        init_db(conn)
        app = MainWindow(conn)
        app.mainloop()
        conn.close()
    except Exception as e:
        # When frozen with --windowed, stderr is invisible — show a dialog instead.
        import tkinter.messagebox
        tkinter.messagebox.showerror("RP Translator Error", str(e))
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="RP Translator — rewrite messages in your WoW character's voice"
    )
    parser.add_argument(
        "--create-migration",
        type=str,
        dest="create_migration",
        metavar="DESCRIPTION",
        help="Create a timestamped migration file template and exit",
    )
    args = parser.parse_args()

    if args.create_migration:
        path = _create_migration_template(args.create_migration)
        print(f"Created migration: {path}")
        sys.exit(0)

    main()
