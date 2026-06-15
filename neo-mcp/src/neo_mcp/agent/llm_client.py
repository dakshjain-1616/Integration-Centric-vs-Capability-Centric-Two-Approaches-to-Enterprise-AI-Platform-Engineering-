"""LLM client abstraction with configurable provider support."""

from __future__ import annotations

import json
import logging
import os
import random
from dataclasses import dataclass, field
from typing import Any, Callable

logger = logging.getLogger("neo_mcp.agent.llm")


@dataclass
class LLMMessage:
    """A message in the LLM conversation."""
    role: str  # "system", "user", "assistant", "tool"
    content: str
    tool_calls: list[dict[str, Any]] | None = None
    tool_call_id: str | None = None
    name: str | None = None


@dataclass
class LLMResponse:
    """Response from an LLM call."""
    content: str
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    model: str = "mock"
    usage: dict[str, int] = field(default_factory=lambda: {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0})


class BaseLLMClient:
    """Abstract base for LLM clients."""

    def __init__(self, model: str = "mock", temperature: float = 0.1) -> None:
        self.model = model
        self.temperature = temperature

    async def chat(self, messages: list[LLMMessage], tools: list[dict[str, Any]] | None = None) -> LLMResponse:
        """Send a chat request to the LLM."""
        raise NotImplementedError

    async def chat_with_tools(
        self,
        messages: list[LLMMessage],
        tools: list[dict[str, Any]],
        max_turns: int = 10,
        tool_executor: Callable | None = None,
    ) -> LLMResponse:
        """Multi-turn chat with tool calling support."""
        current_messages = list(messages)

        for turn in range(max_turns):
            response = await self.chat(current_messages, tools=tools)

            if not response.tool_calls:
                return response

            # Execute tool calls
            if tool_executor:
                for tc in response.tool_calls:
                    tool_name = tc.get("function", {}).get("name", tc.get("name", ""))
                    tool_args = tc.get("function", {}).get("arguments", tc.get("arguments", {}))

                    if isinstance(tool_args, str):
                        try:
                            tool_args = json.loads(tool_args)
                        except json.JSONDecodeError:
                            tool_args = {}

                    # Execute tool
                    result = await tool_executor(tool_name, tool_args)

                    # Add tool result to messages
                    current_messages.append(LLMMessage(
                        role="tool",
                        content=json.dumps(result, default=str),
                        tool_call_id=tc.get("id", f"call_{turn}"),
                        name=tool_name,
                    ))

            # Add assistant response
            current_messages.append(LLMMessage(
                role="assistant",
                content=response.content,
                tool_calls=response.tool_calls,
            ))

        return await self.chat(current_messages)


class MockLLMClient(BaseLLMClient):
    """Mock LLM client for development and testing (no GPU needed)."""

    def __init__(self, model: str = "mock") -> None:
        super().__init__(model=model)
        self._mock_responses: dict[str, str] = {
            "search": "I found the following information from the search results. Let me summarize what's relevant.",
            "get": "Here are the details you requested.",
            "list": "Here is a list of available items.",
            "create": "The item has been created successfully.",
            "update": "The item has been updated successfully.",
            "query": "The query returned the following results.",
            "analyze": "Based on my analysis of the data, here are the key findings:",
            "default": "I've processed your request. Here are the results.",
        }

    async def chat(
        self,
        messages: list[LLMMessage],
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        """Simulate an LLM response. If tools are available, simulate tool selection."""
        last_msg = messages[-1].content.lower() if messages else ""

        # Check if we should simulate a tool call
        if tools and self._should_call_tool(last_msg, messages):
            tool = self._select_tool(last_msg, tools)
            if tool:
                tool_call = {
                    "id": f"call_{random.randint(1000, 9999)}",
                    "type": "function",
                    "function": {
                        "name": tool["name"],
                        "arguments": self._generate_arguments(tool),
                    },
                }
                return LLMResponse(
                    content=f"I'll use the {tool['name']} tool to get this information.",
                    tool_calls=[tool_call],
                    model=self.model,
                )

        # Generate text response
        response_text = self._generate_text(last_msg)
        return LLMResponse(
            content=response_text,
            model=self.model,
        )

    def _should_call_tool(self, last_msg: str, messages: list[LLMMessage]) -> bool:
        """Determine if we should simulate a tool call."""
        # Don't call tools for simple greetings
        if any(g in last_msg for g in ["hello", "hi", "thanks", "thank you"]):
            return False

        # Check if last message was a tool result - if so, synthesize it
        if messages and messages[-1].role == "tool":
            return False

        return True

    def _select_tool(self, last_msg: str, tools: list[dict[str, Any]]) -> dict[str, Any] | None:
        """Select the most appropriate tool based on the message content."""
        keywords = {
            "search": ["search", "find", "look up", "query", "get", "list", "show"],
            "get": ["details", "information", "status", "tell me about"],
            "list": ["list", "show all", "what are"],
            "create": ["create", "new", "add", "make"],
            "update": ["update", "change", "modify", "set"],
            "query": ["execute", "run", "select", "count"],
        }

        best_tool = None
        best_score = 0

        for tool in tools:
            tool_name = tool.get("name", "").lower()
            tool_desc = tool.get("description", "").lower()
            score = 0

            for category, words in keywords.items():
                if category in tool_name:
                    for word in words:
                        if word in last_msg:
                            score += 2

            for word in tool_name.split("_"):
                if word in last_msg:
                    score += 3

            if score > best_score:
                best_score = score
                best_tool = tool

        return best_tool or (tools[0] if tools else None)

    def _generate_arguments(self, tool: dict[str, Any]) -> str:
        """Generate plausible arguments for a tool."""
        args = {}
        schema = tool.get("input_schema", {})
        properties = schema.get("properties", {})

        for prop_name, prop_info in properties.items():
            prop_type = prop_info.get("type", "string")
            if prop_type == "string":
                args[prop_name] = f"sample_{prop_name}"
            elif prop_type == "integer" or prop_type == "number":
                args[prop_name] = 10
            elif prop_type == "array":
                args[prop_name] = ["sample"]
            elif prop_type == "boolean":
                args[prop_name] = True
            else:
                args[prop_name] = f"sample_{prop_name}"

        return json.dumps(args)

    def _generate_text(self, last_msg: str) -> str:
        """Generate a plausible text response."""
        for keyword, response in self._mock_responses.items():
            if keyword in last_msg:
                return response
        return self._mock_responses["default"]


class LLMClientFactory:
    """Factory for creating LLM clients based on configuration."""

    @staticmethod
    def create(
        provider: str = "mock",
        model: str | None = None,
        api_key: str | None = None,
    ) -> BaseLLMClient:
        """Create an LLM client for the specified provider."""
        provider = provider or os.environ.get("LLM_PROVIDER", "mock")
        api_key = api_key or os.environ.get("LLM_API_KEY", "")
        model = model or os.environ.get("LLM_MODEL", "")

        if provider.lower() == "mock":
            return MockLLMClient(model=model or "mock")

        if provider.lower() == "openai":
            # Placeholder for OpenAI integration
            logger.warning("OpenAI client not fully implemented, using mock")
            return MockLLMClient(model=model or "gpt-4o")

        if provider.lower() in ("anthropic", "claude"):
            logger.warning("Anthropic client not fully implemented, using mock")
            return MockLLMClient(model=model or "claude-sonnet-4-20250514")

        if provider.lower() == "openrouter":
            logger.warning("OpenRouter client not fully implemented, using mock")
            return MockLLMClient(model=model or "openrouter/default")

        logger.warning(f"Unknown provider '{provider}', falling back to mock")
        return MockLLMClient()