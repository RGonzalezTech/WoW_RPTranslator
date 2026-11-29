# AGENTS.md

## Database Migrations

Every schema change MUST include a migration file. Run:
```
python main.py --create-migration "short-description"
```
This scaffolds `migrations/YYYYMMDDHHMMSS-short-description.py` with an `up(conn)` function.

Rules:
- Migrations are timestamped and run in order. Never reorder or rename committed migration files.
- Every `up(conn)` must be idempotent — safe to run on a database that already has the change.
- The `.db` lives alongside the `.exe`. Migrations handle the case where the .exe is upgraded but the .db is from an older version.
- `init_db()` detects current state and backfills `_schema_versions` for databases created before the migration system existed.

## Project Conventions

- Package-based tkinter app (`rp_translator/` with `data/`, `llm/`, `ui/` sub-packages). Modules split by concern; largest file ~678 lines.
- Tests in `tests/` directory (organized by package: `data/`, `llm/`, `ui/`), run with `pytest`.
- PyInstaller builds via `.github/workflows/build-exe.yml`. When adding data directories, update the `--add-data` flags.
