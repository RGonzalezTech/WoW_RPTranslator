"""RP Translator — rewrite messages in your WoW character's voice."""

import sqlite3
import sys
import tkinter as tk

from main_window import MainWindow

from database import (
    _seed_schema_versions, _discover_migrations, _run_pending_migrations,
    _create_migration_template, init_db, _db_path,
    add_character, get_character, list_characters, update_character,
    delete_character,
)

from voice_examples import (
    get_voice_examples, add_voice_example, update_voice_example,
    delete_voice_example, clear_voice_examples,
)

from translation_history import (
    save_translation, get_translation_history, delete_translation,
)

from quick_phrases import (
    add_quick_phrase, get_quick_phrases, update_quick_phrase,
    delete_quick_phrase, get_quick_phrase_count,
)

from settings_api import (
    load_settings, save_settings, check_api_key, README_URL,
)

from llm import (
    SYSTEM_PROMPT_TEMPLATE, EMOTE_MODE_INSTRUCTION,
    detect_emote_prefix, inject_emote_instruction,
    build_system_prompt, call_llm,
    VOICE_EXAMPLES_PROMPT, generate_voice_examples,
)

from theme import PALETTE, apply_theme, _style_text

from dialogs import CharacterDialog, _show_api_key_error_dialog
