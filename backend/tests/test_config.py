import pytest

from app.config import ConfigError, Settings, get_settings


@pytest.fixture
def environment(monkeypatch):
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    for name, value in {
        "SUPABASE_URL": "https://fixture.example",
        "SUPABASE_ANON_KEY": "fixture.public.signature",
        "SUPABASE_SERVICE_ROLE_KEY": "fixture.private.signature",
        "GROQ_API_KEY": "gsk_" + "X" * 30,
    }.items():
        monkeypatch.setenv(name, value)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.mark.parametrize(("name", "bad"), [
    ("SUPABASE_URL", "http://fixture.example"),
    ("SUPABASE_URL", "https://fixture.example/"),
    ("SUPABASE_ANON_KEY", "no spaces allowed"),
    ("SUPABASE_SERVICE_ROLE_KEY", "malformed"),
    ("GROQ_API_KEY", "'quoted'"),
])
def test_invalid_setting_names(environment, monkeypatch, name, bad):
    monkeypatch.setenv(name, bad)
    with pytest.raises(ConfigError, match=name) as error:
        assert get_settings()
    assert bad not in str(error.value)


def test_no_groq_in_test(environment, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY")
    assert get_settings("test").groq_api_key is None
    with pytest.raises(ConfigError, match="GROQ_API_KEY"):
        get_settings()
