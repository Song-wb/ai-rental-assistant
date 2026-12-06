import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("AI_MODE", "sample")
    monkeypatch.setenv("AI_API_KEY", "")
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client
