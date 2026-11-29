"""RP Translator — LLM client: OpenRouter API, system prompt builder, emote helpers."""

import json
import os
import re

import requests

# ── System Prompt ──────────────────────────────────────────────────────────────

SYSTEM_PROMPT_TEMPLATE = """{name}, a {race} {class_}.
Backstory: {backstory}
Notes: {notes}

You talk like this:
{voice_examples}

Rewrite messages into your voice — do NOT reply or answer them.
You are a translator, not a conversation partner. Only change the
wording and style; the meaning, facts, and intent stay exactly the
same. Keep it short, like real WoW chat. Game codes
(%t, %f, %n) pass through unchanged."""

EMOTE_MODE_INSTRUCTION = (
    "EMOTE MODE: The text below describes an ACTION the character is performing, "
    "not speech. Rewrite it as a single line of third-person /em narrative -- "
    "physical description, not dialogue. The character is the actor; %t is the "
    "target, never the actor. Write in the character's voice and tone. "
    "No quotes, no 'says,' no '(He does X)' parentheticals. "
    "Game codes (%t, %f, %n) pass through unchanged.\n"
    "\n"
    "Examples of how to rewrite actions:\n"
    '"flips out" -> "whirls around, eyes blazing with fury."\n'
    '"insults %t" -> "fixes %t with a withering stare."\n'
    '"combs fingers through %t\'s hair" -> '
    '"gently runs their fingers through %t\'s hair."\n'
    '"sits down" -> "settles into a seat with a quiet sigh."'
)

# ── Emote Helpers ──────────────────────────────────────────────────────────────

_EMOTE_RE = re.compile(r"^/(?:em|e|me)\s+", re.IGNORECASE)


def detect_emote_prefix(message):
    """Return (is_emote, stripped_message)."""
    m = _EMOTE_RE.match(message)
    if m:
        return True, message[m.end():]
    return False, message


def inject_emote_instruction(prompt, emote_mode):
    """Append emote instruction to prompt when emote_mode is True."""
    if not emote_mode:
        return prompt
    return prompt + "\n\n" + EMOTE_MODE_INSTRUCTION


# ── System Prompt Builder ──────────────────────────────────────────────────────


def build_system_prompt(character, voice_examples=None):
    """Build the system prompt from character dict and optional voice examples list."""
    if voice_examples is None:
        voice_examples = []
    lines = []
    for ex in voice_examples:
        lines.append(f"{ex['before']} -> {ex['after']}")
    examples_text = "\n".join(lines) if lines else ""
    return SYSTEM_PROMPT_TEMPLATE.format(
        name=character["name"],
        race=character["race"],
        class_=character["class"],
        backstory=character.get("backstory", ""),
        notes=character.get("notes", ""),
        voice_examples=examples_text,
    )


# ── LLM Client ─────────────────────────────────────────────────────────────────


def call_llm(system_prompt, user_message, timeout=30):
    """Call OpenRouter API. Returns response text or error string."""
    api_key = os.environ.get("OPENROUTER_API_KEY", "")
    if not api_key:
        return "API key not found. Set OPENROUTER_API_KEY environment variable."

    try:
        resp = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": "deepseek/deepseek-v3.2",
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
            },
            timeout=timeout,
        )
        if resp.status_code != 200:
            return f"API error ({resp.status_code}): {resp.text[:200]}"
        return resp.json()["choices"][0]["message"]["content"]
    except requests.exceptions.Timeout:
        return "Translation timed out. Try again."
    except requests.exceptions.ConnectionError:
        return "Network error. Check your connection."
    except Exception as e:
        return f"Error: {e}"


# ── Voice Example Generator ────────────────────────────────────────────────────

VOICE_EXAMPLES_PROMPT = """{name} is a {race} {class_} in WoW.
Backstory: {backstory}
Notes: {notes}

Write 3 short chat messages and how {name} would say them instead.
Reply with just a JSON array of "before" and "after" pairs. Example:
[
  {{"before": "gj team", "after": "The Light protects us!"}},
  {{"before": "incoming", "after": "They approach from the east!"}},
  {{"before": "thanks", "after": "My gratitude, friend."}}
]"""


def generate_voice_examples(character):
    """Generate voice examples via LLM. Returns a list of {before, after} dicts."""
    system_prompt = VOICE_EXAMPLES_PROMPT.format(
        name=character["name"],
        race=character["race"],
        class_=character["class"],
        backstory=character.get("backstory", ""),
        notes=character.get("notes", ""),
    )
    result = call_llm(system_prompt, "Generate voice examples.")
    try:
        # Try to extract JSON from the response (may be wrapped in markdown fences)
        text = result.strip()
        if text.startswith("```"):
            # Strip markdown code fences
            lines = text.split("\n")
            text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
        examples = json.loads(text)
        if isinstance(examples, list):
            return examples
    except (json.JSONDecodeError, ValueError):
        pass
    # Fallback: parse as text lines
    examples = []
    for line in result.strip().split("\n"):
        line = line.strip()
        if " -> " in line:
            before, after = line.split(" -> ", 1)
            examples.append({"before": before.strip(), "after": after.strip()})
    return examples
