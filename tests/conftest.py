import pytest

@pytest.fixture(autouse=True)
def local_operator_token(monkeypatch):
    monkeypatch.setenv("AGENTJAM_API_TOKEN", "test_only_operator_token_0123456789abcdef")
