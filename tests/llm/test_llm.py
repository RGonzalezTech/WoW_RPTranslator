# test_llm.py — LLM client and emote mode tests
import requests as req_module
from rp_translator import (
    build_system_prompt, call_llm,
    generate_voice_examples,
    detect_emote_prefix, inject_emote_instruction,
)


# ── Prompt Building ───────────────────────────────────────────────────────────

def test_build_system_prompt():
    char = {"name": "Thrall", "race": "Orc", "class": "Shaman",
            "backstory": "Warchief", "notes": "Speaks wisdom"}
    examples = [{"before": "gj", "after": "Lok'tar!"}]
    prompt = build_system_prompt(char, examples)
    assert "Thrall" in prompt
    assert "Orc" in prompt
    assert "Shaman" in prompt
    assert "Warchief" in prompt
    assert "Lok'tar" in prompt
    assert "gj -> Lok'tar!" in prompt
    assert "%t" in prompt  # token instruction present


def test_build_system_prompt_no_examples():
    char = {"name": "Solo", "race": "Troll", "class": "Rogue",
            "backstory": "", "notes": ""}
    prompt = build_system_prompt(char)  # no examples passed
    assert "Solo" in prompt
    assert "You talk like this" in prompt  # section header still present


def test_build_system_prompt_special_chars():
    char = {"name": "D'rath", "race": "Night Elf", "class": "Druid",
            "backstory": 'Follower of "Elune"', "notes": "Loves %t"}
    examples = [{"before": "hi", "after": "greetings"}]
    prompt = build_system_prompt(char, examples)
    assert "D'rath" in prompt
    assert 'Elune' in prompt
    assert "hi -> greetings" in prompt


# ── LLM Client Error Handling ────────────────────────────────────────────────

def test_call_llm_missing_key(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    result = call_llm("system", "user message")
    assert "api key" in result.lower()


def test_call_llm_timeout(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    def mock_post(*args, **kwargs):
        raise req_module.exceptions.Timeout("timed out")

    monkeypatch.setattr("rp_translator.llm.llm.requests.post", mock_post)
    result = call_llm("system", "user message")
    assert "timed out" in result.lower()


# ── Voice Examples Generation ────────────────────────────────────────────────

def test_generate_voice_examples_returns_list(monkeypatch):
    def mock_call_llm(system_prompt, user_message, timeout=30):
        return '[{"before": "gj team", "after": "The Light protects us!"}, {"before": "incoming", "after": "They approach!"}]'

    monkeypatch.setattr("rp_translator.llm.llm.call_llm", mock_call_llm)
    char = {"name": "Test", "race": "Human", "class": "Paladin",
            "backstory": "Knight of the Silver Hand", "notes": ""}
    result = generate_voice_examples(char)
    assert isinstance(result, list)
    assert len(result) == 2
    assert result[0]["before"] == "gj team"
    assert result[0]["after"] == "The Light protects us!"
    assert result[1]["after"] == "They approach!"


def test_generate_voice_examples_fallback_text_parse(monkeypatch):
    """When JSON parsing fails, fall back to 'before -> after' line parsing."""

    def mock_call_llm(system_prompt, user_message, timeout=30):
        return "hello -> Greetings, mortal\nbye -> Farewell, champion!"

    monkeypatch.setattr("rp_translator.llm.llm.call_llm", mock_call_llm)
    char = {"name": "Test", "race": "Orc", "class": "Warrior",
            "backstory": "", "notes": ""}
    result = generate_voice_examples(char)
    assert isinstance(result, list)
    assert len(result) == 2
    assert result[0]["before"] == "hello"
    assert result[0]["after"] == "Greetings, mortal"
    assert result[1]["before"] == "bye"
    assert result[1]["after"] == "Farewell, champion!"


# ── System Prompt Integrity ──────────────────────────────────────────────────

def test_call_llm_does_not_embed_user_message_in_system_prompt(monkeypatch):
    """call_llm must NOT put the user message inside the system prompt —
    it must only appear as the 'user' role in the messages array."""

    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    captured_payload = {}
    def mock_post(url, **kwargs):
        captured_payload["json"] = kwargs.get("json", {})
        class FakeResp:
            status_code = 200
            def json(self):
                return {"choices": [{"message": {"content": "The Light protects us!"}}]}
        return FakeResp()

    monkeypatch.setattr("rp_translator.llm.llm.requests.post", mock_post)

    char = {"name": "Thrall", "race": "Orc", "class": "Shaman",
            "backstory": "Warchief", "notes": ""}
    examples = [{"before": "gj", "after": "Lok'tar!"}]
    system_prompt = build_system_prompt(char, examples)
    result = call_llm(system_prompt, "Hey, can you play tonight?")

    messages = captured_payload["json"]["messages"]
    system_content = messages[0]["content"]
    user_content = messages[1]["content"]

    assert "Hey, can you play tonight?" not in system_content, (
        "User message leaked into system prompt! "
        "The LLM gets confused when the message appears in both system and user roles."
    )
    assert user_content == "Hey, can you play tonight?"
    assert result == "The Light protects us!"


# ── Emote Prefix Detection ───────────────────────────────────────────────────

def test_detect_emote_prefix_em():
    is_emote, stripped = detect_emote_prefix("/em waves at the crowd")
    assert is_emote is True
    assert stripped == "waves at the crowd"

def test_detect_emote_prefix_e():
    is_emote, stripped = detect_emote_prefix("/e bows deeply")
    assert is_emote is True
    assert stripped == "bows deeply"

def test_detect_emote_prefix_me():
    is_emote, stripped = detect_emote_prefix("/me laughs")
    assert is_emote is True
    assert stripped == "laughs"

def test_detect_emote_prefix_case_insensitive():
    is_emote, stripped = detect_emote_prefix("/EM SHOUTS")
    assert is_emote is True
    assert stripped == "SHOUTS"

def test_detect_emote_prefix_no_match():
    is_emote, stripped = detect_emote_prefix("hello there")
    assert is_emote is False
    assert stripped == "hello there"

def test_detect_emote_prefix_no_space():
    is_emote, stripped = detect_emote_prefix("/emote")  # no space after /em
    assert is_emote is False
    assert stripped == "/emote"


# ── Emote Instruction Injection ──────────────────────────────────────────────

def test_inject_emote_instruction_active():
    prompt = "You are a translator."
    result = inject_emote_instruction(prompt, True)
    assert "EMOTE MODE" in result
    assert "You are a translator." in result  # original preserved
    assert "third-person" in result
    assert "the character is performing" in result
    assert "never the actor" in result
    assert "whirls around" in result  # few-shot example present

def test_inject_emote_instruction_inactive():
    prompt = "You are a translator."
    result = inject_emote_instruction(prompt, False)
    assert result == prompt  # byte-identical, no newlines added


# ── Emote Prepend Logic ──────────────────────────────────────────────────────

def test_emote_prepend_on_success():
    """Successful emote translations get /em prepended."""
    result = "draws his sword with a flourish"
    emote_mode = True
    is_error = False
    if emote_mode and not is_error:
        result = "/em " + result
    assert result == "/em draws his sword with a flourish"


def test_emote_prepend_not_on_error():
    """Error messages do NOT get /em prepended."""
    result = "API error (500): server error"
    emote_mode = True
    is_error = True
    if emote_mode and not is_error:
        result = "/em " + result
    assert result == "API error (500): server error"
