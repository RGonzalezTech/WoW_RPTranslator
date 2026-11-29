from rp_translator import load_settings, check_api_key


def test_settings_defaults():
    settings = load_settings()
    assert "hotkey" in settings
    assert "always_on_top" in settings
    assert settings["always_on_top"] is False


def test_check_api_key_missing(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    result = check_api_key()
    assert result is not None
    assert "OPENROUTER_API_KEY" in result


def test_check_api_key_present(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "«redacted:sk-…»")
    result = check_api_key()
    assert result is None
