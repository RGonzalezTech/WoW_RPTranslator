from rp_translator import load_settings, check_api_key


def test_settings_defaults():
    from rp_translator import load_settings
    settings = load_settings()
    assert "hotkey" in settings
    assert "always_on_top" in settings
    assert settings["always_on_top"] is False


def test_check_api_key_missing(monkeypatch):
    from rp_translator import check_api_key
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    result = check_api_key()
    assert result is not None
    assert "OPENROUTER_API_KEY" in result


def test_check_api_key_present(monkeypatch):
    from rp_translator import check_api_key
    monkeypatch.setenv("OPENROUTER_API_KEY", "«redacted:sk-…»")
    result = check_api_key()
    assert result is None
