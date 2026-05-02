from __future__ import annotations

import json
from flask import Blueprint, Response, current_app, jsonify, request, stream_with_context

from app.extensions import runtime
from app.services.serializers import parse_message_payload, parse_session_payload

agent_bp = Blueprint("agent", __name__)


@agent_bp.post("/session")
def create_session():
    payload = request.get_json(silent=True) or {}
    parsed = parse_session_payload(payload, current_app.config["DEFAULT_USER_ID"])

    session = runtime.create_session(
        user_id=parsed["user_id"],
        session_id=parsed["session_id"] or None,
        state={},
    )

    return jsonify(
        {
            "ok": True,
            "session": session,
        }
    ), 201


@agent_bp.post("/message")
def message():
    try:
        payload = request.get_json(silent=True) or {}
        parsed = parse_message_payload(payload, current_app.config["DEFAULT_USER_ID"])
        result = runtime.run_turn(
            session_id=parsed["session_id"],
            user_id=parsed["user_id"],
            text=parsed["message"],
        )
        return jsonify(
            {
                "ok": True,
                "session_id": result.session_id,
                "user_id": result.user_id,
                "final_text": result.final_text,
                "state": result.state,
                "events": result.events,
            }
        )
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400
    except Exception as e:
        current_app.logger.exception("Failed to process /message")
        return jsonify({"ok": False, "error": "Internal server error", "detail": str(e)}), 500


@agent_bp.post("/message/stream")
def message_stream():
    try:
        payload = request.get_json(silent=True) or {}
        parsed = parse_message_payload(payload, current_app.config["DEFAULT_USER_ID"])
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400

    @stream_with_context
    def generate():
        yield f"retry: {current_app.config['SSE_RETRY_MS']}\n\n"

        try:
            events = runtime.stream_turn(
                session_id=parsed["session_id"],
                user_id=parsed["user_id"],
                text=parsed["message"],
            )
            for item in events:
                yield runtime.sse_format(item["data"], event=item["type"])
        except Exception as e:
            current_app.logger.exception("Failed to process /message/stream")
            yield runtime.sse_format(
                {"ok": False, "error": "Internal server error", "detail": str(e)},
                event="error",
            )

    headers = {
        "Content-Type": "text/event-stream",
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        "X-Accel-Buffering": "no",
    }
    return Response(generate(), headers=headers)