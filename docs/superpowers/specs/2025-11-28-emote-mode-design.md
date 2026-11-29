# /em Mode — Emote-Style Translation

**Date:** 2025-11-28
**Issue:** [#7](https://github.com/RGonzalezTech/rp_translator/issues/7)

## Intent

Give the user control over whether a translation produces dialogue (speech)
or narrative action (emote). Right now the LLM guesses; an explicit emote
mode removes ambiguity.

## Why

WoW RP uses `/em` for actions vs `/say` for speech. Muscle memory: typing
`/em do a backflip` is how players already express actions in chat.

## Goals

- Detect `/em`, `/e`, `/me` prefixes on input and auto-switch to emote mode
- Strip the prefix before sending to the LLM
- Append an emote-mode instruction to the system prompt when active
- Output is third-person narrative, no quotes, no dialogue tags
- Prepend `/em ` to the LLM output in code before copying to clipboard
  (deterministic — paste directly into WoW chat with no editing)
- Game codes (`%t`, `%f`, `%n`) still pass through unchanged

## Non-goals

- Persisting emote mode in settings (session-level only)
- A manual toggle checkbox (prefix detection covers the workflow; toggle can
  be added later if needed)
- Modifying the translation output in code beyond prepending `/em `

## Approach

Single approach: prefix detection only. When the input starts with `/em `,
`/e `, or `/me `, strip the prefix and inject an emote instruction into the
system prompt. No UI changes. No schema changes.

Alternatives considered:
- **Toggle checkbox:** adds UI clutter for a workflow that's automatic via
  prefix. Add later if the detection-only pattern proves insufficient.
- **Persistent setting:** over-engineering for a per-message concern.

## Design

### Detection (in `_translate`)

```
if user_message matches r'^/(?:em|e|me)\s+':
    emote_mode = True
    user_message = stripped message after prefix
else:
    emote_mode = False
```

### System prompt injection

```
if emote_mode:
    system_prompt += \n\nEMOTE_MODE_INSTRUCTION
```

Where `EMOTE_MODE_INSTRUCTION` is:

```
EMOTE MODE: The message describes an action, not speech. Rewrite it
as a short third-person narrative emote — no quotes, no dialogue tags.
Game codes (%t, %f, %n) pass through unchanged.
```

### Output prepend (in `_on_translate_done`)

```
if emote_mode and result is not an error:
    result = "/em " + result
```

This runs AFTER the LLM returns, so the LLM never sees the `/em` prefix.
It's applied before displaying in the result box and before copying to
clipboard — the user pastes directly into WoW chat.

### Files changed

- `rp_translator.py` only:
  - New string constant `EMOTE_MODE_INSTRUCTION` (~line 399)
  - Prefix detection + stripping in `_translate()` (~line 1192)
  - Emote instruction appended to `system_prompt` before `call_llm` (~line 1201)
  - Prepend `/em ` to result in `_on_translate_done()` if emote_mode was set
  - Closure captures `emote_mode` flag into the thread callback

### What stays the same

- `build_system_prompt()` — no signature change; the emote instruction is
  appended at the call site, keeping the function's contract clean
- The `"Translate: ..."` prefix on `user_message` — unchanged
- Game code preservation — already in the base system prompt; repeated in
  the emote instruction as a safety net
