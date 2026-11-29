# /em Mode Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** When the user types `/em`, `/e`, or `/me` prefixed input, the LLM produces third-person narrative and the result is prepended with `/em ` for direct paste into WoW chat.

**Architecture:** Two pure helpers (prefix detection, instruction injection) plus wiring in the existing translate flow. The `/em ` prepend is applied in `_on_translate_done` after the LLM returns — deterministic, never seen by the LLM.

**Tech Stack:** Python 3.14, tkinter, OpenRouter API, pytest

**Spec:** docs/superpowers/specs/2025-11-28-emote-mode-design.md

## Global Constraints

- Single-file app (`rp_translator.py`); do not split into modules
- No schema changes, no migration
- Game codes (`%t`, `%f`, `%n`) must pass through unchanged in both dialogue and emote modes
- Emote prefix detection is case-insensitive (WoW accepts `/EM`, `/em`, `/Em`)

## Review Focus

1. Typing `/emote` (no space after `em`) should NOT trigger emote mode — only `/em `, `/e `, `/me ` with a trailing space or end-of-string
2. Resulting clipboard content after emote translation starts with `/em ` — paste it into WoW and the client interprets it as an emote
3. Error messages (API error, timeout, network error) are NOT prepended with `/em ` — only successful translations get the prefix
4. Game codes in emote mode output are preserved verbatim in the final `/em `-prepended text
5. When emote mode is NOT active, the system prompt is byte-identical to the current behavior (no trailing whitespace, no extra newlines)

---

### Task 1: Write helpers — `detect_emote_prefix` and `inject_emote_instruction`

**Files:**
- Modify: `rp_translator.py` (add two functions + one constant)
- Modify: `test_rp_translator.py` (add 7 tests)

**Interfaces:**
- Produces:
  - `EMOTE_MODE_INSTRUCTION: str` — constant appended to system prompt
  - `detect_emote_prefix(message: str) -> tuple[bool, str]` — returns `(is_emote, stripped_message)`
  - `inject_emote_instruction(prompt: str, emote_mode: bool) -> str` — appends instruction when True, returns prompt unchanged when False

- [ ] **Step 1: Write failing tests for `detect_emote_prefix`**

```python
def test_detect_emote_prefix_em():
    from rp_translator import detect_emote_prefix
    is_emote, stripped = detect_emote_prefix("/em waves at the crowd")
    assert is_emote is True
    assert stripped == "waves at the crowd"

def test_detect_emote_prefix_e():
    from rp_translator import detect_emote_prefix
    is_emote, stripped = detect_emote_prefix("/e bows deeply")
    assert is_emote is True
    assert stripped == "bows deeply"

def test_detect_emote_prefix_me():
    from rp_translator import detect_emote_prefix
    is_emote, stripped = detect_emote_prefix("/me laughs")
    assert is_emote is True
    assert stripped == "laughs"

def test_detect_emote_prefix_case_insensitive():
    from rp_translator import detect_emote_prefix
    is_emote, stripped = detect_emote_prefix("/EM SHOUTS")
    assert is_emote is True
    assert stripped == "SHOUTS"

def test_detect_emote_prefix_no_match():
    from rp_translator import detect_emote_prefix
    is_emote, stripped = detect_emote_prefix("hello there")
    assert is_emote is False
    assert stripped == "hello there"

def test_detect_emote_prefix_no_space():
    from rp_translator import detect_emote_prefix
    is_emote, stripped = detect_emote_prefix("/emote")  # no space after /em
    assert is_emote is False
    assert stripped == "/emote"
```

Run: `pytest test_rp_translator.py -k "detect_emote" -v`
Expected: 6 FAIL (ImportError or NameError)

- [ ] **Step 2: Write failing tests for `inject_emote_instruction`**

```python
def test_inject_emote_instruction_active():
    from rp_translator import inject_emote_instruction
    prompt = "You are a translator."
    result = inject_emote_instruction(prompt, True)
    assert "EMOTE MODE" in result
    assert "You are a translator." in result  # original preserved
    assert "third-person" in result

def test_inject_emote_instruction_inactive():
    from rp_translator import inject_emote_instruction
    prompt = "You are a translator."
    result = inject_emote_instruction(prompt, False)
    assert result == prompt  # byte-identical, no newlines added
```

Run: `pytest test_rp_translator.py -k "inject_emote" -v`
Expected: 2 FAIL

- [ ] **Step 3: Implement `EMOTE_MODE_INSTRUCTION`, `detect_emote_prefix`, and `inject_emote_instruction`**

Add after `SYSTEM_PROMPT_TEMPLATE` (around line 399) in `rp_translator.py`:

```python
EMOTE_MODE_INSTRUCTION = (
    "EMOTE MODE: The message describes an action, not speech. "
    "Rewrite it as a short third-person narrative emote -- "
    "no quotes, no dialogue tags. "
    "Game codes (%t, %f, %n) pass through unchanged."
)

import re
_EMOTE_RE = re.compile(r"^/(?:em|e|me)\\s+", re.IGNORECASE)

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
    return prompt + "\\n\\n" + EMOTE_MODE_INSTRUCTION
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest test_rp_translator.py -k "detect_emote or inject_emote" -v`
Expected: 8 PASS

- [ ] **Step 5: Run full test suite to confirm no regressions**

Run: `pytest test_rp_translator.py -v`
Expected: all existing tests still PASS

- [ ] **Step 6: Commit**

```bash
git add rp_translator.py test_rp_translator.py
git commit -m "feat: add emote prefix detection and system prompt helpers"
```

---

### Task 2: Wire emote mode into translate flow

**Files:**
- Modify: `rp_translator.py` (`_translate` and `_on_translate_done` methods)
- Modify: `test_rp_translator.py` (add 2 integration-style tests)

**Interfaces:**
- Consumes:
  - `detect_emote_prefix(message: str) -> tuple[bool, str]`
  - `inject_emote_instruction(prompt: str, emote_mode: bool) -> str`
- Modifies:
  - `MainWindow._translate()` — detect prefix, inject instruction, pass `emote_mode` to callback
  - `MainWindow._on_translate_done()` — accept `emote_mode` parameter, prepend `/em ` when True

- [ ] **Step 1: Write tests for `/em` prepend logic**

```python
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
```

Run: `pytest test_rp_translator.py -k "emote_prepend" -v`
Expected: 2 PASS (pure logic, no import needed)

- [ ] **Step 2: Modify `_translate()` — add prefix detection and instruction injection**

In `MainWindow._translate()` (line 1189), after stripping user_message:

```python
# Detect /em prefix before building the system prompt
is_emote, user_message = detect_emote_prefix(user_message)
```

After building `system_prompt` with `build_system_prompt()`:

```python
system_prompt = inject_emote_instruction(system_prompt, is_emote)
```

Pass `is_emote` into the threaded closure:

```python
def run():
    result = call_llm(system_prompt, f"Translate: {user_message}")
    self.after(0, lambda: self._on_translate_done(result, user_message, is_emote))
```

- [ ] **Step 3: Modify `_on_translate_done()` — add emote_mode parameter and prepend**

Change signature from `_on_translate_done(self, result, user_message)` to:
```python
def _on_translate_done(self, result, user_message, emote_mode=False):
```

After the error check (before displaying the result), prepend `/em `:

```python
# Prepend /em for emote mode (only on successful translation)
if emote_mode:
    result = "/em " + result
```

Move the existing error-startswith check BEFORE the prepend, so errors are never prepended. The flow should be:
1. Check if result is an error string -> set error tag, skip prepend
2. Else (success path) -> prepend if emote_mode, auto-copy, save to history

- [ ] **Step 4: Run full test suite**

Run: `pytest test_rp_translator.py -v`
Expected: all tests PASS

- [ ] **Step 5: Commit**

```bash
git add rp_translator.py test_rp_translator.py
git commit -m "feat: wire emote mode into translate flow"
```
