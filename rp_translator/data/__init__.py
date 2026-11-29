"""RP Translator — data layer: database, CRUD operations, settings."""

from rp_translator.data.database import (
    _seed_schema_versions, _discover_migrations, _run_pending_migrations,
    _create_migration_template, init_db, _db_path,
    add_character, get_character, list_characters, update_character,
    delete_character,
)
from rp_translator.data.voice_examples import (
    get_voice_examples, add_voice_example, update_voice_example,
    delete_voice_example, clear_voice_examples,
)
from rp_translator.data.translation_history import (
    save_translation, get_translation_history, delete_translation,
)
from rp_translator.data.quick_phrases import (
    add_quick_phrase, get_quick_phrases, update_quick_phrase,
    delete_quick_phrase, get_quick_phrase_count,
)
from rp_translator.data.settings_api import (
    load_settings, save_settings, check_api_key, README_URL,
)
