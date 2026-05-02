from __future__ import annotations

import asyncio
import json
import uuid
from dataclasses import dataclass
from typing import Any, AsyncGenerator, Dict, List, Optional

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from app.agents.exam_agent import root_agent


@dataclass
class TurnResult:
    session_id: str
    user_id: str
    events: List[Dict[str, Any]]
    final_text: str
    state: Dict[str, Any]


class ADKRuntime:
    def __init__(self, app_name: str):
        self.app_name = app_name
        self.session_service = InMemorySessionService()
        self.runner = Runner(
            app_name=self.app_name,
            agent=root_agent,
            session_service=self.session_service,
        )

    def create_session(
        self,
        user_id: str,
        session_id: Optional[str] = None,
        state: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        session_id = session_id or str(uuid.uuid4())
        state = state or {}

        session = self.session_service.create_session(
            app_name=self.app_name,
            user_id=user_id,
            session_id=session_id,
            state=state,
        )
        return {
            "session_id": session.id,
            "user_id": user_id,
            "state": getattr(session, "state", state),
        }

    def _build_message(self, text: str) -> types.Content:
        return types.Content(
            role="user",
            parts=[types.Part(text=text)],
        )

    async def _run_turn_async(self, session_id: str, user_id: str, text: str) -> TurnResult:
        message = self._build_message(text)
        events: List[Dict[str, Any]] = []
        final_text_parts: List[str] = []

        async for event in self.runner.run_async(
            session_id=session_id,
            user_id=user_id,
            new_message=message,
        ):
            serialized = self.serialize_event(event)
            events.append(serialized)

            text_chunk = serialized.get("text")
            if text_chunk:
                final_text_parts.append(text_chunk)

        session = self.session_service.get_session(
            app_name=self.app_name,
            user_id=user_id,
            session_id=session_id,
        )

        return TurnResult(
            session_id=session_id,
            user_id=user_id,
            events=events,
            final_text="\n".join(p for p in final_text_parts if p).strip(),
            state=getattr(session, "state", {}) or {},
        )

    def run_turn(self, session_id: str, user_id: str, text: str) -> TurnResult:
        return asyncio.run(self._run_turn_async(session_id, user_id, text))

    async def stream_turn_async(
        self, session_id: str, user_id: str, text: str
    ) -> AsyncGenerator[Dict[str, Any], None]:
        message = self._build_message(text)

        async for event in self.runner.run_async(
            session_id=session_id,
            user_id=user_id,
            new_message=message,
        ):
            yield {
                "type": "event",
                "data": self.serialize_event(event),
            }

        session = self.session_service.get_session(
            app_name=self.app_name,
            user_id=user_id,
            session_id=session_id,
        )
        yield {
            "type": "done",
            "data": {
                "session_id": session_id,
                "user_id": user_id,
                "state": getattr(session, "state", {}) or {},
            },
        }

    def stream_turn(self, session_id: str, user_id: str, text: str):
        async def collect():
            items = []
            async for item in self.stream_turn_async(session_id, user_id, text):
                items.append(item)
            return items

        return asyncio.run(collect())

    def serialize_event(self, event: Any) -> Dict[str, Any]:
        author = getattr(event, "author", None)
        actions = getattr(event, "actions", None)
        content = getattr(event, "content", None)

        text_parts: List[str] = []
        if content and getattr(content, "parts", None):
            for part in content.parts:
                if getattr(part, "text", None):
                    text_parts.append(part.text)

        return {
            "author": author,
            "actions": actions.model_dump() if hasattr(actions, "model_dump") else None,
            "text": "\n".join(text_parts).strip(),
            "raw": event.model_dump() if hasattr(event, "model_dump") else str(event),
        }

    def sse_format(self, payload: Dict[str, Any], event: Optional[str] = None) -> str:
        lines = []
        if event:
            lines.append(f"event: {event}")
        lines.append(f"data: {json.dumps(payload, ensure_ascii=False)}")
        return "\n".join(lines) + "\n\n"