from fastapi.testclient import TestClient

from app import config
from app.main import app


def test_settings_guarded_and_validated(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "SETTINGS_FILE", tmp_path / "s.json")
    monkeypatch.setattr(config, "settings", dict(config.settings))
    c = TestClient(app, base_url="http://127.0.0.1")
    good = {"stake": 3, "max_daily": 12, "min_edge": 0.07, "late_scale": True}
    assert c.post("/api/settings", json=good).status_code == 403
    assert c.post("/api/settings", json={**good, "stake": 99}, headers={"X-Bot": "1"}).status_code == 422
    assert c.post("/api/settings", json=good, headers={"X-Bot": "1"}).status_code == 200
    assert (tmp_path / "s.json").exists()
    assert c.get("/api/trades.csv").text.startswith("time,side")
