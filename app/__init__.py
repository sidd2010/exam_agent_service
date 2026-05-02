from __future__ import annotations

import logging
import os

from flask import Flask, jsonify

from app.api.agent_routes import agent_bp
from app.config import Config
from app.extensions import runtime as runtime_ref
from app.services.adk_runtime import ADKRuntime


def create_app(config_object=Config) -> Flask:
    app = Flask("exam_agent_service")
    app.config.from_object(config_object)

    os.makedirs(app.config["OUTPUT_DIR"], exist_ok=True)

    logging.basicConfig(
        level=logging.DEBUG if app.config["DEBUG"] else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    import app.extensions as extensions
    extensions.runtime = ADKRuntime(app_name=app.config["ADK_APP_NAME"])

    app.register_blueprint(agent_bp, url_prefix="/api")

    @app.get("/health")
    def health():
        return jsonify(
            {
                "ok": True,
                "service": "exam-agent-service",
                "app_name": app.config["ADK_APP_NAME"],
            }
        )

    @app.get("/")
    def index():
        return jsonify(
            {
                "ok": True,
                "message": "Interactive Exam Agent API",
                "routes": [
                    "POST /api/session",
                    "POST /api/message",
                    "POST /api/message/stream",
                    "GET /health",
                ],
            }
        )
    return app