"""Bounded, single-tenant access for an invited Focus Group demo."""

import os
import json
import secrets
import sqlite3
import threading
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from flask import abort, g, jsonify, request, send_from_directory

from .config import Config


METERED_PATHS = {
    "/api/graph/ontology/generate",
    "/api/graph/build",
    "/api/simulation/prepare",
    "/api/simulation/start",
    "/api/simulation/interview",
    "/api/simulation/interview/batch",
    "/api/simulation/interview/all",
    "/api/report/generate",
    "/api/report/chat",
    "/api/report/tools/search",
    "/api/report/tools/statistics",
}


def _positive_limit(name, default):
    value = int(os.environ.get(name, str(default)))
    if value < 1:
        raise ValueError(f"{name} must be a positive integer")
    return value


def _reserve_daily_job(database_path, limit):
    """Persist one shared daily allowance across process restarts."""
    Path(database_path).parent.mkdir(parents=True, exist_ok=True)
    today = datetime.now(timezone.utc).date().isoformat()
    with sqlite3.connect(database_path, timeout=10) as db:
        db.execute("CREATE TABLE IF NOT EXISTS daily_jobs (day TEXT PRIMARY KEY, used INTEGER NOT NULL)")
        db.execute("BEGIN IMMEDIATE")
        used = db.execute("SELECT used FROM daily_jobs WHERE day = ?", (today,)).fetchone()
        if used is not None and used[0] >= limit:
            return False
        db.execute(
            "INSERT INTO daily_jobs(day, used) VALUES (?, 1) "
            "ON CONFLICT(day) DO UPDATE SET used = used + 1", (today,)
        )
        db.execute("DELETE FROM daily_jobs WHERE day < date(?, '-14 days')", (today,))
    return True


def configure_demo(app, static_dir=None):
    """Attach shared-password access, CSRF barrier, quotas and built SPA files."""
    password = os.environ.get("DEMO_PASSWORD", "")
    if len(password) < 16 or password.startswith("replace-with-"):
        raise ValueError("DEMO_PASSWORD must be a unique secret of at least 16 characters")
    max_projects = _positive_limit("DEMO_MAX_PROJECTS", 10)
    max_jobs = _positive_limit("DEMO_MAX_JOBS_PER_DAY", 60)
    app.config["MAX_CONTENT_LENGTH"] = 12 * 1024 * 1024
    static_dir = Path(static_dir or Path(__file__).resolve().parents[2] / "frontend" / "dist")
    if not (static_dir / "index.html").is_file():
        raise RuntimeError("Built frontend missing; run npm run build before starting the demo")
    database_path = Path(Config.UPLOAD_FOLDER) / "demo_quota.sqlite3"
    project_lock = threading.Lock()
    pending_projects = 0
    simulation_lock = threading.Lock()
    pending_simulations = 0

    @app.before_request
    def guard_demo():
        nonlocal pending_projects, pending_simulations
        if request.path in {"/health", "/health/ready"}:
            return None
        credentials = request.authorization
        if (credentials is None or credentials.type != "basic" or
                credentials.username != "demo" or
                not secrets.compare_digest(credentials.password or "", password)):
            response = jsonify({"success": False, "error": "Demo requires a password"})
            response.status_code = 401
            response.headers["WWW-Authenticate"] = 'Basic realm="AI Focus Group demo"'
            return response
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            if request.headers.get("X-Demo-Request") != "1":
                return jsonify({"success": False, "error": "Demo request header missing"}), 403
            if request.path == "/api/graph/ontology/generate":
                from .models.project import ProjectManager

                with project_lock:
                    if (len(ProjectManager.list_projects(limit=max_projects)) + pending_projects
                            >= max_projects):
                        return jsonify({"success": False, "error": "Demo project limit reached"}), 429
                    pending_projects += 1
                    g.demo_project_reservation = True
            if request.path == "/api/simulation/start":
                from .services.simulation_runner import SimulationRunner

                with simulation_lock:
                    active = any(process.poll() is None
                                 for process in SimulationRunner._processes.copy().values())
                    if active or pending_simulations:
                        return jsonify({"success": False,
                                        "error": "Một phiên mô phỏng khác đang chạy. Hãy thử lại sau."}), 429
                    pending_simulations += 1
                    g.demo_simulation_reservation = True
            if request.path in METERED_PATHS and not _reserve_daily_job(database_path, max_jobs):
                return jsonify({"success": False, "error": "Demo daily job limit reached"}), 429
        return None

    @app.after_request
    def demo_headers(response):
        nonlocal pending_projects, pending_simulations
        if getattr(g, "demo_project_reservation", False):
            with project_lock:
                pending_projects -= 1
        if getattr(g, "demo_simulation_reservation", False):
            with simulation_lock:
                pending_simulations -= 1
        if request.path.startswith("/api/") and response.status_code >= 500:
            response = jsonify({"success": False, "error": "Dịch vụ tạm thời gặp lỗi. Vui lòng thử lại sau."})
            response.status_code = 503
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/health/ready")
    def demo_readiness():
        """Check the configured Ollama model without generating any tokens."""
        from focus_group_runtime import local_model_settings

        settings = local_model_settings()
        parsed = urlsplit(settings["url"])
        tags_url = urlunsplit((parsed.scheme, parsed.netloc, "/api/tags", "", ""))
        try:
            with urllib.request.urlopen(tags_url, timeout=3) as response:
                models = json.load(response).get("models", [])
            available = any(
                model.get("name") == settings["model_type"] or
                model.get("model") == settings["model_type"]
                for model in models if isinstance(model, dict)
            )
        except (OSError, ValueError, TypeError):
            available = False
        if not available:
            return jsonify(status="not_ready", reason="Ollama model unavailable"), 503
        return jsonify(status="ready")

    @app.route("/", defaults={"path": ""})
    @app.route("/<path:path>")
    def demo_spa(path):
        if path.startswith("api/") or path.startswith("health"):
            abort(404)
        file_path = static_dir / path
        if path and file_path.is_file():
            return send_from_directory(static_dir, path)
        return send_from_directory(static_dir, "index.html")

    return app
