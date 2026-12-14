import pytest

from kg.config import ConfigError, Settings, get_settings

REQUIRED = {
    "AZURE_OPENAI_ENDPOINT": "https://example.invalid",
    "AZURE_OPENAI_API_KEY": "super-secret-key-123",
    "AZURE_OPENAI_DEPLOYMENT": "dep",
    "AZURE_OPENAI_API_VERSION": "v1",
    "NEO4J_PASSWORD": "password123",
}


@pytest.fixture(autouse=True)
def clean_env(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # no stray .env
    get_settings.cache_clear()
    for k in REQUIRED:
        monkeypatch.delenv(k, raising=False)
    yield
    get_settings.cache_clear()


def test_missing_key_names_variable_without_secrets(monkeypatch):
    for k, v in REQUIRED.items():
        if k != "AZURE_OPENAI_API_KEY":
            monkeypatch.setenv(k, v)
    with pytest.raises(ConfigError) as exc:
        get_settings()
    msg = str(exc.value)
    assert "AZURE_OPENAI_API_KEY" in msg
    assert not any(v in msg for v in REQUIRED.values())


def test_loads_when_complete(monkeypatch):
    for k, v in REQUIRED.items():
        monkeypatch.setenv(k, v)
    s = Settings()
    assert s.neo4j_user == "neo4j" and s.neo4j_uri == "bolt://localhost:7687"


def test_dropped_lists_are_for_the_head_of_logistics_and_the_process_office_unless_set(monkeypatch):  # T-PERM-08
    for k, v in REQUIRED.items():
        monkeypatch.setenv(k, v)
    assert Settings().admin_roles == "Head of Logistics, Process Office"
    monkeypatch.setenv("ADMIN_ROLES", "Head of Logistics")
    assert Settings().admin_roles == "Head of Logistics"
