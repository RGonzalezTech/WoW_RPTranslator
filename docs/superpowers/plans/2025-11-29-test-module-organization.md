# Test Module Organization Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Split the single 899-line `test_rp_translator.py` (69 tests) into a `tests/` package mirroring the `rp_translator/` package structure, with shared fixtures in `conftest.py`.

**Architecture:** Tests live in `tests/` with sub-packages matching `rp_translator/{data,llm,ui}`. Each target source module gets its own `test_<module>.py`. Shared fixtures (`conn`, `bare_conn`, `tk_root`) move to `tests/conftest.py` so pytest discovers them automatically. The old `test_rp_translator.py` is deleted after all tasks pass. No test logic changes — pure file-split.

**Tech Stack:** pytest, Python 3.11+, tkinter (for UI tests)

**Spec:** None (mechanical reorganization; the 69 passing tests are the spec — same test functions, same assertions, same pass count after the move)

## Global Constraints

- All 69 tests must pass after reorganization
- Test function names, bodies, and assertions must not change (copy verbatim)
- Imports: tests import from `rp_translator` (the public re-export package), same as today
- `tests/conftest.py` holds the three shared fixtures: `conn`, `bare_conn`, `tk_root`
- `_load_migration_up()` helper stays in `tests/data/test_database.py` (only used there)
- `pytest` discovers from `tests/` directory without extra config (no pytest.ini needed)
- Delete `test_rp_translator.py` only after all new test files pass

## Review Focus

1. Blank `from rp_translator import ...` line that doesn't actually import anything used in that module (lint noise)
2. `tk_root` fixture at module scope — verify tkinter import guard fires correctly when imported from conftest
3. Missing `__init__.py` in any `tests/` subdirectory breaking discovery
4. `_load_migration_up()` still resolves migration file path relative to correct directory after the move
5. The `unittest.mock.patch` paths in database tests still reference `rp_translator.data.database._app_dir` (unchanged since imports resolve through the package)

---

### Task 1: Create tests directory structure and conftest

**Files:**
- Create: `tests/__init__.py`
- Create: `tests/conftest.py`
- Create: `tests/data/__init__.py`
- Create: `tests/llm/__init__.py`
- Create: `tests/ui/__init__.py`

**Interfaces:**
- Produces: `tests/conftest.py` with three fixtures: `conn`, `bare_conn`, `tk_root`

- [ ] **Step 1: Create directory tree**

```bash
mkdir -p tests/data tests/llm tests/ui
```

- [ ] **Step 2: Create `tests/__init__.py` (empty)** and sub-package `__init__.py` files

- [ ] **Step 3: Write `tests/conftest.py`** with the three shared fixtures

Copy from `test_rp_translator.py`:
- `conn` fixture (lines 15-19): `sqlite3.connect(":memory:")`, calls `init_db(conn)`, returns conn
- `bare_conn` fixture (lines 486-492): `sqlite3.connect(":memory:")`, PRAGMA foreign_keys, yield, close
- `tk_root` fixture (lines 814-821): module scope, `tk.Tk()`, withdraw, yield, destroy
- Imports needed: `sqlite3`, `pytest`, `from rp_translator import init_db`

- [ ] **Step 4: Verify tests still run (69 pass) with conftest in place but old test file still present**

Run: `uv run pytest test_rp_translator.py -v`
Expected: 69 passed (conftest fixtures won't conflict with inline fixtures)

- [ ] **Step 5: Commit**

```bash
git add tests/
git commit -m "test: create tests/ directory structure and shared conftest fixtures"
```

---

### Task 2: Split data-layer tests

**Files:**
- Create: `tests/data/test_database.py` (21 tests)
- Create: `tests/data/test_voice_examples.py` (6 tests)
- Create: `tests/data/test_translation_history.py` (9 tests)
- Create: `tests/data/test_quick_phrases.py` (8 tests)
- Create: `tests/data/test_settings_api.py` (3 tests)

**Interfaces:**
- Consumes: `conn` and `bare_conn` fixtures from `tests/conftest.py`
- Produces: All data-layer test modules

- [ ] **Step 1: Write `tests/data/test_database.py`**

Copy these sections from `test_rp_translator.py` verbatim:
- Character CRUD: `test_add_and_get_character` through `test_delete_character_cascades_voice_examples` (lines 24-64)
- Migration: `test_migration_parses_old_format` through `test_migration_1_idempotent_on_already_migrated` (lines 206-323) plus `_load_migration_up()` helper (lines 195-203)
- Migration system: `test_seed_schema_versions_state_c_already_migrated` through `test_create_migration_creates_dir_if_missing` (lines 495-667)

Remove the duplicate `import pytest` on line 812 (that's in the UI section). Move `from unittest.mock import patch` imports to top of file. Keep `from rp_translator import ...` imports — add any missing ones for the functions used (e.g., `_seed_schema_versions`, `_discover_migrations`, `_run_pending_migrations`, `_create_migration_template` are already re-exported from the package).

Imports at top:
```python
import os
import sqlite3
from unittest.mock import patch
import pytest
from rp_translator import (
    init_db, add_character, get_character, list_characters, update_character,
    delete_character, get_voice_examples,
    _seed_schema_versions, _discover_migrations, _run_pending_migrations,
    _create_migration_template,
)
```

Remove `conn` fixture (now in conftest). Remove `bare_conn` fixture (now in conftest).

- [ ] **Step 2: Write `tests/data/test_voice_examples.py`**

Copy from `test_rp_translator.py` lines 69-119:
- `test_voice_examples_empty_for_new_character` through `test_voice_examples_isolated_per_character` (6 tests)

Imports:
```python
from rp_translator import (
    add_character, get_voice_examples, add_voice_example, update_voice_example,
    delete_voice_example, clear_voice_examples,
)
```

- [ ] **Step 3: Write `tests/data/test_translation_history.py`**

Copy from `test_rp_translator.py` lines 124-190:
- `test_save_translation` through `test_delete_translation` (9 tests)

Imports:
```python
import time
from rp_translator import (
    add_character, delete_character,
    save_translation, get_translation_history, delete_translation,
)
```

- [ ] **Step 4: Write `tests/data/test_quick_phrases.py`**

Copy from `test_rp_translator.py` lines 750-808:
- `test_add_and_get_quick_phrases` through `test_quick_phrase_cascade_on_character_delete` (8 tests)

Imports:
```python
from rp_translator import (
    add_character, delete_character,
    add_quick_phrase, get_quick_phrases, update_quick_phrase,
    delete_quick_phrase, get_quick_phrase_count,
)
```

- [ ] **Step 5: Write `tests/data/test_settings_api.py`**

Copy from `test_rp_translator.py`:
- `test_settings_defaults` (lines 328-333)
- `test_check_api_key_missing` (lines 375-380)
- `test_check_api_key_present` (lines 383-387)

Imports:
```python
from rp_translator import load_settings, check_api_key
```

- [ ] **Step 6: Run data-layer tests**

Run: `uv run pytest tests/data/ -v`
Expected: 47 passed (21 + 6 + 9 + 8 + 3)

- [ ] **Step 7: Commit**

```bash
git add tests/data/
git commit -m "test: split data-layer tests into per-module test files"
```

---

### Task 3: Split LLM tests

**Files:**
- Create: `tests/llm/test_llm.py` (18 tests)

**Interfaces:**
- Consumes: nothing from earlier tasks beyond conftest
- Produces: `tests/llm/test_llm.py`

- [ ] **Step 1: Write `tests/llm/test_llm.py`**

Copy from `test_rp_translator.py`:
- `test_build_system_prompt` through `test_build_system_prompt_special_chars` (lines 338-370)
- `test_call_llm_missing_key` (lines 390-394)
- `test_call_llm_timeout` (lines 397-408)
- `test_generate_voice_examples_returns_list` through `test_generate_voice_examples_fallback_text_parse` (lines 411-444)
- `test_call_llm_does_not_embed_user_message_in_system_prompt` (lines 447-481)
- `test_detect_emote_prefix_em` through `test_emote_prepend_not_on_error` (lines 672-745)

Imports at top:
```python
import requests as req_module
from rp_translator import (
    build_system_prompt, call_llm,
    generate_voice_examples,
    detect_emote_prefix, inject_emote_instruction,
)
```

Note: The `test_call_llm_timeout` and `test_call_llm_does_not_embed_user_message_in_system_prompt` tests use `monkeypatch.setattr("rp_translator.llm.llm.requests.post", ...)` — these paths remain valid since the target module is unchanged.

- [ ] **Step 2: Run LLM tests**

Run: `uv run pytest tests/llm/ -v`
Expected: 18 passed

- [ ] **Step 3: Commit**

```bash
git add tests/llm/
git commit -m "test: split LLM tests into tests/llm/test_llm.py"
```

---

### Task 4: Split UI tests and delete old file

**Files:**
- Create: `tests/ui/test_main_window.py` (4 tests)
- Delete: `test_rp_translator.py`

**Interfaces:**
- Consumes: `conn` and `tk_root` fixtures from conftest

- [ ] **Step 1: Write `tests/ui/test_main_window.py`**

Copy from `test_rp_translator.py` lines 824-899:
- `test_refresh_quick_phrases_no_character` through `test_character_switch_refreshes_quick_phrases` (4 tests)

Remove the duplicate `import pytest` on line 812 and `tk_root` fixture (now in conftest).

Imports:
```python
from tkinter import ttk
from rp_translator import MainWindow, add_character, add_quick_phrase
```

- [ ] **Step 2: Run full test suite from tests/**

Run: `uv run pytest tests/ -v`
Expected: 69 passed

- [ ] **Step 3: Run full test suite one more time to confirm old file is redundant**

Run: `uv run pytest test_rp_translator.py tests/ -v`
Expected: 138 passed (69 dupes + 69 new). Then delete `test_rp_translator.py`.

- [ ] **Step 4: Final verification — only tests/ runs**

Run: `uv run pytest tests/ -v`
Expected: 69 passed

- [ ] **Step 5: Commit**

```bash
git rm test_rp_translator.py
git add tests/ui/
git commit -m "test: split UI tests into tests/ui/test_main_window.py, remove old test_rp_translator.py"
```

---

### Post-Migration Cleanup

After all 4 tasks pass, verify:

- [ ] `uv run pytest tests/ -v` — 69 passed, 0 failures
- [ ] No `test_rp_translator.py` exists
- [ ] `tests/` mirrors `rp_translator/` structure: `data/`, `llm/`, `ui/`
- [ ] Each `__init__.py` is present in every subdirectory
- [ ] All imports use `from rp_translator import ...` (public API), none import from submodules directly
