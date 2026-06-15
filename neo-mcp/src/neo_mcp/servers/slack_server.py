"""Slack MCP Server with mock enterprise data and permission annotations."""

from __future__ import annotations

from typing import Any

from .base import EnterpriseMCPServer


MOCK_CHANNELS = [
    {"id": "C001", "name": "phoenix-project", "topic": "Project Phoenix discussion", "members": 15, "purpose": "Coordination for the Phoenix platform migration"},
    {"id": "C002", "name": "engineering-team", "topic": "Engineering team updates", "members": 45, "purpose": "Engineering team standups and discussions"},
    {"id": "C003", "name": "incidents", "topic": "Production incident response", "members": 30, "purpose": "Incident response coordination"},
    {"id": "C004", "name": "general", "topic": "Company-wide announcements", "members": 500, "purpose": "Company announcements and updates"},
    {"id": "C005", "name": "design-discussions", "topic": "Architecture and design", "members": 25, "purpose": "Architecture discussions and RFC reviews"},
]

MOCK_MESSAGES = [
    {"id": "M001", "channel": "phoenix-project", "user": "alice.chen", "text": "Team, we have a blocker on PHOENIX-104 - load testing is blocked waiting for dev environment. Can someone from ops help?", "ts": "2025-03-21T09:15:00Z", "thread_ts": None, "reactions": ["+1:3", "rocket:2"]},
    {"id": "M002", "channel": "phoenix-project", "user": "frank.lee", "text": "The load testing environment needs the new k8s cluster to be provisioned. I've filed a ticket with the infra team.", "ts": "2025-03-21T09:20:00Z", "thread_ts": "M001", "reactions": []},
    {"id": "M003", "channel": "phoenix-project", "user": "bob.smith", "text": "The database migration PR is ready for review! @alice.chen @frank.lee please take a look when you get a chance.", "ts": "2025-03-20T14:30:00Z", "thread_ts": None, "reactions": ["eyes:2"]},
    {"id": "M004", "channel": "phoenix-project", "user": "alice.chen", "text": "Sprint 3 ends on March 24. We need to complete auth migration and API gateway rate limiting. Let's focus on these two items.", "ts": "2025-03-20T10:00:00Z", "thread_ts": None, "reactions": ["+1:5"]},
    {"id": "M005", "channel": "engineering-team", "user": "david.wilson", "text": "Reminder: Architecture review for Phoenix API v2 is tomorrow at 2pm.", "ts": "2025-03-21T08:00:00Z", "thread_ts": None, "reactions": ["calendar:3"]},
    {"id": "M006", "channel": "incidents", "user": "eve.johnson", "text": "We're investigating a partial outage on the legacy auth service. New platform migration is unaffected.", "ts": "2025-03-21T07:45:00Z", "thread_ts": None, "reactions": []},
    {"id": "M007", "channel": "phoenix-project", "user": "grace.kim", "text": "API documentation for v2 endpoints is published. Check the docs portal for details.", "ts": "2025-03-19T16:00:00Z", "thread_ts": None, "reactions": ["book:4"]},
    {"id": "M008", "channel": "design-discussions", "user": "alice.chen", "text": "Proposed architecture for the new customer data tier: we're going with a CQRS pattern using event sourcing.", "ts": "2025-03-18T11:00:00Z", "thread_ts": None, "reactions": ["+1:8", "brain:3"]},
]


class SlackServer(EnterpriseMCPServer):
    """Enterprise Slack MCP Server with mock data."""

    def __init__(self, port: int = 8003) -> None:
        super().__init__(
            name="slack",
            version="1.0.0",
            description="Enterprise Slack integration - messaging, channels, and team communication",
            host="127.0.0.1",
            port=port,
        )
        self._register_tools()

    # --- Public API wrappers ---
    async def list_channels(self) -> list[dict[str, Any]]:
        return await self._list_channels()

    async def search_messages(self, query: str, channel: str = "", user: str = "") -> list[dict[str, Any]]:
        return await self._search_messages(query=query, channel=channel, user=user)

    async def get_channel_history(self, channel: str, limit: int = 10) -> list[dict[str, Any]]:
        return await self._get_channel_history(channel=channel, limit=limit)

    def _register_tools(self) -> None:
        self.register_tool(
            name="search_messages",
            description="Search messages across channels by query text.",
            handler=self._search_messages,
            permissions_required=["slack:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                    "channel": {"type": "string", "description": "Limit to specific channel"},
                    "user": {"type": "string", "description": "Filter by user"},
                },
                "required": ["query"],
            },
        )
        self.register_tool(
            name="list_channels",
            description="List all accessible Slack channels.",
            handler=self._list_channels,
            permissions_required=["slack:read"],
            input_schema={
                "type": "object",
                "properties": {},
            },
        )
        self.register_tool(
            name="send_message",
            description="Send a message to a Slack channel.",
            handler=self._send_message,
            permissions_required=["slack:write"],
            input_schema={
                "type": "object",
                "properties": {
                    "channel": {"type": "string", "description": "Channel name"},
                    "text": {"type": "string", "description": "Message text"},
                },
                "required": ["channel", "text"],
            },
        )
        self.register_tool(
            name="get_channel_history",
            description="Get recent messages from a channel.",
            handler=self._get_channel_history,
            permissions_required=["slack:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "channel": {"type": "string", "description": "Channel name"},
                    "limit": {"type": "integer", "description": "Max messages to return"},
                },
                "required": ["channel"],
            },
        )
        self.register_tool(
            name="list_thread_replies",
            description="List all replies in a message thread.",
            handler=self._list_thread_replies,
            permissions_required=["slack:read"],
            input_schema={
                "type": "object",
                "properties": {
                    "channel": {"type": "string", "description": "Channel name"},
                    "thread_ts": {"type": "string", "description": "Timestamp of parent message"},
                },
                "required": ["channel", "thread_ts"],
            },
        )

    async def _search_messages(self, query: str, channel: str = "", user: str = "") -> list[dict[str, Any]]:
        q = query.lower()
        results = [m for m in MOCK_MESSAGES if q in m["text"].lower()]
        if channel:
            results = [m for m in results if m["channel"].lower() == channel.lower()]
        if user:
            results = [m for m in results if user.lower() in m["user"].lower()]
        return results

    async def _list_channels(self) -> list[dict[str, Any]]:
        return MOCK_CHANNELS

    async def _send_message(self, channel: str, text: str) -> dict[str, Any]:
        new_msg = {
            "id": f"M{len(MOCK_MESSAGES) + 1:03d}",
            "channel": channel.lower(),
            "user": "system",
            "text": text,
            "ts": "2025-03-21T12:00:00Z",
            "thread_ts": None,
            "reactions": [],
        }
        MOCK_MESSAGES.append(new_msg)
        return {"status": "sent", "message_id": new_msg["id"], "channel": channel}

    async def _get_channel_history(self, channel: str, limit: int = 10) -> list[dict[str, Any]]:
        results = [m for m in MOCK_MESSAGES if m["channel"].lower() == channel.lower() and m["thread_ts"] is None]
        return results[-limit:]

    async def _list_thread_replies(self, channel: str, thread_ts: str) -> list[dict[str, Any]]:
        return [m for m in MOCK_MESSAGES if m["channel"].lower() == channel.lower() and m.get("thread_ts") == thread_ts]