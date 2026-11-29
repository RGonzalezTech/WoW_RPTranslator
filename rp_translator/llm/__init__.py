"""RP Translator — LLM client: OpenRouter API, system prompt builder, emote helpers."""

from rp_translator.llm.llm import (
    SYSTEM_PROMPT_TEMPLATE, EMOTE_MODE_INSTRUCTION,
    detect_emote_prefix, inject_emote_instruction,
    build_system_prompt, call_llm,
    VOICE_EXAMPLES_PROMPT, generate_voice_examples,
)
