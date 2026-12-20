from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.config import settings
from app.main import app


def test_health_and_dashboard_are_available_without_integrations() -> None:
    client = TestClient(app)
    assert client.get("/health").json() == {"status": "ok"}
    page = client.get("/")
    assert page.status_code == 200
    assert "Harbor &amp; Pine" in page.text


def test_dashboard_api_requires_configured_basic_auth(monkeypatch) -> None:
    monkeypatch.setattr(settings, "dashboard_password", SecretStr("test-password"))
    client = TestClient(app)
    assert client.get("/api/login").status_code == 401
    assert client.get("/api/login", auth=("admin", "test-password")).json() == {"ok": True}
