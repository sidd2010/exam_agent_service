from __future__ import annotations

from typing import Any, Dict


def parse_message_payload(payload: Dict[str, Any], default_user_id: str) -> Dict[str, str]:
    if not isinstance(payload, dict):
        raise ValueError("Invalid JSON payload.")

    session_id = (payload.get("session_id") or "").strip()
    user_id = (payload.get("user_id") or default_user_id).strip()
    message = (payload.get("message") or "").strip()

    if not session_id:
        raise ValueError("session_id is required.")
    if not message:
        raise ValueError("message is required.")

    return {
        "session_id": session_id,
        "user_id": user_id,
        "message": message,
    }


def parse_session_payload(payload: Dict[str, Any], default_user_id: str) -> Dict[str, str]:
    payload = payload or {}
    user_id = (payload.get("user_id") or default_user_id).strip()
    session_id = (payload.get("session_id") or "").strip()

    return {
        "user_id": user_id,
        "session_id": session_id,
    }