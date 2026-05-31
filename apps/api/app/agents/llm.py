"""LLM client — calls an OpenAI-compatible chat completions API."""

import json
import logging
from collections.abc import AsyncGenerator
from dataclasses import dataclass, field

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


@dataclass
class ToolCall:
    """A tool call from the LLM."""

    id: str
    name: str
    arguments: dict


@dataclass
class ChatMessage:
    """A chat message."""

    role: str
    content: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_call_id: str | None = None


@dataclass
class ChatResponse:
    """Response from the LLM."""

    message: ChatMessage
    finish_reason: str | None = None
    usage: dict = field(default_factory=dict)


def _build_tools_payload(tools: list[dict] | None) -> list[dict] | None:
    """Convert tool definitions to OpenAI format."""
    if not tools:
        return None
    return [
        {
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t.get("description", ""),
                "parameters": t.get("parameters", {}),
            },
        }
        for t in tools
    ]


async def chat_completion(
    messages: list[dict],
    model: str | None = None,
    tools: list[dict] | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> ChatResponse:
    """Call the LLM chat completion API (non-streaming).

    Args:
        messages: List of message dicts with role/content
        model: Model override (defaults to settings.llm_model)
        tools: Tool definitions in OpenAI format
        temperature: Temperature override
        max_tokens: Max tokens override

    Returns:
        ChatResponse with the assistant's message
    """
    url = f"{settings.llm_base_url.rstrip('/')}/chat/completions"
    headers = {"Content-Type": "application/json"}
    if settings.llm_api_key:
        headers["Authorization"] = f"Bearer {settings.llm_api_key}"

    payload: dict = {
        "model": model or settings.llm_model,
        "messages": messages,
        "temperature": temperature or settings.llm_temperature,
        "max_tokens": max_tokens or settings.llm_max_tokens,
    }

    tools_payload = _build_tools_payload(tools)
    if tools_payload:
        payload["tools"] = tools_payload

    async with httpx.AsyncClient(timeout=120) as client:
        response = await client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()

    choice = data["choices"][0]
    msg = choice["message"]

    # Parse tool calls
    tool_calls = []
    if msg.get("tool_calls"):
        for tc in msg["tool_calls"]:
            try:
                args = json.loads(tc["function"]["arguments"])
            except (json.JSONDecodeError, KeyError):
                args = {}
            tool_calls.append(
                ToolCall(
                    id=tc["id"],
                    name=tc["function"]["name"],
                    arguments=args,
                )
            )

    return ChatResponse(
        message=ChatMessage(
            role=msg.get("role", "assistant"),
            content=msg.get("content"),
            tool_calls=tool_calls,
        ),
        finish_reason=choice.get("finish_reason"),
        usage=data.get("usage", {}),
    )


async def chat_completion_stream(
    messages: list[dict],
    model: str | None = None,
    tools: list[dict] | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> AsyncGenerator[dict, None]:
    """Stream LLM chat completion responses.

    Yields raw SSE chunks from the API.
    """
    url = f"{settings.llm_base_url.rstrip('/')}/chat/completions"
    headers = {"Content-Type": "application/json"}
    if settings.llm_api_key:
        headers["Authorization"] = f"Bearer {settings.llm_api_key}"

    payload: dict = {
        "model": model or settings.llm_model,
        "messages": messages,
        "temperature": temperature or settings.llm_temperature,
        "max_tokens": max_tokens or settings.llm_max_tokens,
        "stream": True,
    }

    tools_payload = _build_tools_payload(tools)
    if tools_payload:
        payload["tools"] = tools_payload

    async with httpx.AsyncClient(timeout=120) as client:
        async with client.stream("POST", url, json=payload, headers=headers) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.startswith("data: "):
                    continue
                data_str = line[6:]
                if data_str.strip() == "[DONE]":
                    break
                try:
                    yield json.loads(data_str)
                except json.JSONDecodeError:
                    continue
