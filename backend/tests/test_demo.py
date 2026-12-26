"""Demo access, browser routing and persistent cost caps without external APIs."""

import base64
import io

import pytest
from flask import Flask, jsonify

from app.config import Config
from app.demo import _reserve_daily_job, configure_demo


def _auth():
    token = base64.b64encode(b"demo:demo-password-123456789").decode("ascii")
    return {"Authorization": f"Basic {token}"}


def test_demo_requires_password_and_built_frontend(monkeypatch, tmp_path):
    static = tmp_path / "dist"
    static.mkdir()
    app = Flask(__name__)
    with pytest.raises(ValueError, match="DEMO_PASSWORD"):
        configure_demo(app, static)
    monkeypatch.setenv("DEMO_PASSWORD", "replace-with-a-random-password-at-least-16-characters")
    with pytest.raises(ValueError, match="DEMO_PASSWORD"):
        configure_demo(Flask(__name__), static)
    monkeypatch.setenv("DEMO_PASSWORD", "demo-password-123456789")
    with pytest.raises(RuntimeError, match="Built frontend"):
        configure_demo(Flask(__name__), static)


def test_demo_auth_csrf_spa_and_persistent_quota(monkeypatch, tmp_path):
    monkeypatch.setenv("DEMO_PASSWORD", "demo-password-123456789")
    monkeypatch.setenv("DEMO_MAX_JOBS_PER_DAY", "1")
    monkeypatch.setattr(Config, "UPLOAD_FOLDER", str(tmp_path / "uploads"))
    static = tmp_path / "dist"
    static.mkdir()
    (static / "index.html").write_text("demo page", encoding="utf-8")
    (static / "assets").mkdir()
    (static / "assets" / "app.js").write_text("demo asset", encoding="utf-8")
    app = Flask(__name__)
    app.add_url_rule("/health", endpoint="health", view_func=lambda: jsonify(status="ok"))
    app.add_url_rule("/api/report/chat", endpoint="chat", methods=["POST"],
                     view_func=lambda: jsonify(success=True))
    app.add_url_rule("/api/fail", endpoint="fail", view_func=lambda: (
        jsonify(error="internal path and provider details", traceback="private stack"), 500))
    configure_demo(app, static)
    client = app.test_client()

    assert client.get("/").status_code == 401
    assert client.get("/health").status_code == 200
    assert client.get("/", headers=_auth()).data == b"demo page"
    assert client.get("/report/example", headers=_auth()).data == b"demo page"
    assert client.get("/assets/app.js", headers=_auth()).data == b"demo asset"
    assert client.get("/api/not-found", headers=_auth()).status_code == 404
    assert client.get("/api/fail", headers=_auth()).json == {
        "success": False, "error": "Dịch vụ tạm thời gặp lỗi. Vui lòng thử lại sau."}
    assert client.post("/api/report/chat", headers=_auth()).status_code == 403
    headers = {**_auth(), "X-Demo-Request": "1"}
    assert client.post("/api/report/chat", headers=headers).status_code == 200
    assert client.post("/api/report/chat", headers=headers).status_code == 429
    assert not _reserve_daily_job(tmp_path / "uploads" / "demo_quota.sqlite3", 1)


def test_demo_limits_projects_before_llm_call(monkeypatch, tmp_path):
    from app.models.project import ProjectManager

    monkeypatch.setenv("DEMO_PASSWORD", "demo-password-123456789")
    monkeypatch.setenv("DEMO_MAX_PROJECTS", "1")
    monkeypatch.setattr(Config, "UPLOAD_FOLDER", str(tmp_path / "uploads"))
    monkeypatch.setattr(ProjectManager, "list_projects", lambda limit: [object()])
    static = tmp_path / "dist"
    static.mkdir()
    (static / "index.html").write_text("demo", encoding="utf-8")
    app = Flask(__name__)
    app.add_url_rule("/api/graph/ontology/generate", methods=["POST"],
                     view_func=lambda: jsonify(success=True))
    configure_demo(app, static)
    headers = {**_auth(), "X-Demo-Request": "1"}
    assert app.test_client().post("/api/graph/ontology/generate", headers=headers).status_code == 429


def test_readiness_checks_local_model_without_generating(monkeypatch, tmp_path):
    import focus_group_runtime
    import app.demo as demo

    monkeypatch.setenv("DEMO_PASSWORD", "demo-password-123456789")
    monkeypatch.setattr(Config, "UPLOAD_FOLDER", str(tmp_path / "uploads"))
    monkeypatch.setattr(focus_group_runtime, "local_model_settings", lambda: {
        "url": "http://ollama:11434/v1", "model_type": "qwen2.5:3b"})
    static = tmp_path / "dist"
    static.mkdir()
    (static / "index.html").write_text("demo", encoding="utf-8")
    app = configure_demo(Flask(__name__), static)
    client = app.test_client()
    monkeypatch.setattr(demo.urllib.request, "urlopen",
                        lambda url, timeout: io.BytesIO(b'{"models": []}'))
    assert client.get("/health/ready").status_code == 503
    monkeypatch.setattr(demo.urllib.request, "urlopen",
                        lambda url, timeout: io.BytesIO(b'{"models": [{"name": "qwen2.5:3b"}]}'))
    assert client.get("/health/ready").json == {"status": "ready"}


def test_demo_allows_only_one_active_simulation(monkeypatch, tmp_path):
    from app.services.simulation_runner import SimulationRunner

    monkeypatch.setenv("DEMO_PASSWORD", "demo-password-123456789")
    monkeypatch.setattr(Config, "UPLOAD_FOLDER", str(tmp_path / "uploads"))
    static = tmp_path / "dist"
    static.mkdir()
    (static / "index.html").write_text("demo", encoding="utf-8")
    app = Flask(__name__)
    app.add_url_rule("/api/simulation/start", methods=["POST"],
                     view_func=lambda: jsonify(success=True))
    configure_demo(app, static)
    monkeypatch.setattr(SimulationRunner, "_processes",
                        {"sim_active": type("LiveProcess", (), {"poll": lambda self: None})()})
    headers = {**_auth(), "X-Demo-Request": "1"}
    response = app.test_client().post("/api/simulation/start", headers=headers)
    assert response.status_code == 429
