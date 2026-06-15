"""Agent session management with isolated state per conversation."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from .llm_client import LLMMessage


@dataclass
class AgentSession:
    """Represents an isolated agent conversation session."""

    id: str = field(default_factory=lambda: f"session_{uuid.uuid4().hex[:12]}")
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    messages: list[LLMMessage] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    context: dict[str, Any] = field(default_factory=dict)
    user_id: str = "unknown"
    max_messages: int = 100

    def add_message(self, message: LLMMessage) -> None:
        """Add a message to the session history."""
        self.messages.append(message)
        self.updated_at = datetime.now(timezone.utc).isoformat()
        # Trim if exceeding max
        if len(self.messages) > self.max_messages:
            # Keep system message if present, trim the rest
            system_msgs = [m for m in self.messages if m.role == "system"]
            recent = [m for m in self.messages if m.role != "system"][-self.max_messages + len(system_msgs):]
            self.messages = system_msgs + recent

    def get_messages(self, limit: int | None = None) -> list[LLMMessage]:
        """Get session messages, optionally limited."""
        if limit and len(self.messages) > limit:
            return self.messages[-limit:]
        return list(self.messages)

    def set_context(self, key: str, value: Any) -> None:
        """Set a context value for this session."""
        self.context[key] = value

    def get_context(self, key: str, default: Any = None) -> Any:
        """Get a context value."""
        return self.context.get(key, default)

    def clear(self) -> None:
        """Clear session messages (keep metadata and context)."""
        self.messages.clear()
        self.updated_at = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "message_count": len(self.messages),
            "user_id": self.user_id,
            "metadata": self.metadata,
        }


class SessionManager:
    """Manages multiple agent sessions."""

    def __init__(self) -> None:
        self._sessions: dict[str, AgentSession] = {}
        self._max_sessions = 1000

    def create_session(self, user_id: str = "unknown") -> AgentSession:
        """Create a new session."""
        session = AgentSession(user_id=user_id)
        self._sessions[session.id] = session

        # Evict oldest if over limit
        if len(self._sessions) > self._max_sessions:
            oldest = min(self._sessions.values(), key=lambda s: s.created_at)
            del self._sessions[oldest.id]

        return session

    def get_session(self, session_id: str) -> AgentSession | None:
        """Get a session by ID."""
        return self._sessions.get(session_id)

    def delete_session(self, session_id: str) -> bool:
        """Delete a session."""
        if session_id in self._sessions:
            del self._sessions[session_id]
            return True
        return False

    def list_sessions(self, user_id: str | None = None) -> list[AgentSession]:
        """List all sessions, optionally filtered by user."""
        if user_id:
            return [s for s in self._sessions.values() if s.user_id == user_id]
        return list(self._sessions.values())

    def cleanup_inactive(self, max_age_hours: int = 24) -> int:
        """Remove sessions inactive for more than max_age_hours."""
        count = 0
        now = datetime.now(timezone.utc)
        to_remove = []
        for sid, session in self._sessions.items():
            updated = datetime.fromisoformat(session.updated_at)
            if (now - updated).total_seconds() > max_age_hours * 3600:
                to_remove.append(sid)
        for sid in to_remove:
            del self._sessions[sid]
            count += 1
        return count