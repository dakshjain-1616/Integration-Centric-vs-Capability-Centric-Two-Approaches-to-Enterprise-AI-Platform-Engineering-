"""Agent runtime core with tool discovery, LLM integration, and structured tool-calling loop."""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Callable

from .llm_client import BaseLLMClient, LLMClientFactory, LLMMessage, LLMResponse
from .session import AgentSession, SessionManager

logger = logging.getLogger("neo_mcp.agent.runtime")


class AgentRuntime:
    """Core agent execution engine with tool discovery and structured tool-calling loop.

    The agent runtime connects to an MCP Gateway (or a tool provider function),
    discovers available tools, and orchestrates LLM-driven tool calls in a
    structured observe → think → act → observe loop.
    """

    def __init__(
        self,
        tool_provider: Callable[[], list[dict[str, Any]]] | None = None,
        tool_executor: Callable[[str, dict[str, Any]], Any] | None = None,
        llm_client: BaseLLMClient | None = None,
        session_manager: SessionManager | None = None,
    ) -> None:
        self._tool_provider = tool_provider or (lambda: [])
        self._tool_executor = tool_executor
        self._llm = llm_client or LLMClientFactory.create("mock")
        self._sessions = session_manager or SessionManager()

    async def discover_tools(self) -> list[dict[str, Any]]:
        """Discover available tools from the MCP Gateway or tool provider."""
        tools = self._tool_provider() if self._tool_provider else []
        logger.info(f"Discovered {len(tools)} tools")
        return tools

    async def execute_tool(self, tool_name: str, arguments: dict[str, Any]) -> Any:
        """Execute a tool call through the executor."""
        if self._tool_executor:
            return await self._tool_executor(tool_name, arguments)
        return {"error": "No tool executor configured"}

    async def chat(
        self,
        session_id: str,
        message: str,
        user_id: str = "unknown",
        system_prompt: str | None = None,
        max_tool_turns: int = 10,
    ) -> dict[str, Any]:
        """Process a user message through the LLM with tool calling.

        This implements the core observe → think → act → observe loop.
        """
        # Get or create session
        session = self._sessions.get_session(session_id)
        if not session:
            session = self._sessions.create_session(user_id=user_id)
            if system_prompt:
                session.add_message(LLMMessage(role="system", content=system_prompt))

        # Add user message
        session.add_message(LLMMessage(role="user", content=message))

        # Discover tools
        tools = await self.discover_tools()
        tools_for_llm = []
        for t in tools:
            tools_for_llm.append({
                "name": t.get("name", ""),
                "description": t.get("description", ""),
                "input_schema": t.get("input_schema", {}),
            })

        # Run LLM with tool calling loop
        messages = session.get_messages()

        response = await self._llm.chat_with_tools(
            messages=messages,
            tools=tools_for_llm,
            max_turns=max_tool_turns,
            tool_executor=self._execute_tool_for_llm,
        )

        # Add assistant response to session
        session.add_message(LLMMessage(role="assistant", content=response.content))

        return {
            "session_id": session.id,
            "response": response.content,
            "tool_calls": response.tool_calls,
            "tool_results": getattr(response, "_tool_results", []),
            "usage": response.usage,
        }

    async def _execute_tool_for_llm(
        self,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> Any:
        """Execute a tool during LLM tool-calling loop."""
        logger.info(f"Executing tool: {tool_name}({arguments})")
        start = time.time()
        try:
            result = await self.execute_tool(tool_name, arguments)
            duration = time.time() - start
            logger.info(f"Tool {tool_name} completed in {duration:.2f}s")
            return result
        except Exception as e:
            logger.error(f"Tool {tool_name} failed: {e}")
            return {"error": str(e)}

    def get_session(self, session_id: str) -> AgentSession | None:
        return self._sessions.get_session(session_id)

    def create_session(self, user_id: str = "unknown") -> AgentSession:
        return self._sessions.create_session(user_id=user_id)

    def get_session_manager(self) -> SessionManager:
        return self._sessions