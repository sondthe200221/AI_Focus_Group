"""Single-process WSGI demo behind Uvicorn's thread-pool adapter."""

import os

from uvicorn.middleware.wsgi import WSGIMiddleware

from app import create_app
from app.config import Config
from app.demo import configure_demo
from focus_group_runtime import local_model_settings


if os.environ.get("DEMO_MODE") != "1":
    raise RuntimeError("DEMO_MODE=1 is required for the password-protected server")
if Config.DEBUG:
    raise RuntimeError("FLASK_DEBUG must be disabled for the demo")
errors = Config.validate()
if errors:
    raise RuntimeError("Required LLM/Zep configuration is missing")
if any(value.startswith("replace-with-") for value in (Config.LLM_API_KEY, Config.ZEP_API_KEY)):
    raise RuntimeError("Replace the placeholder Gemini and Zep credentials")
if not Config.LLM_MODEL_NAME.lower().startswith("gemini"):
    raise RuntimeError("LLM_MODEL_NAME must select a Gemini model")
local_model_settings()

app = WSGIMiddleware(configure_demo(create_app()))
