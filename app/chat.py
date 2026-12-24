"""LangChain -> Ollama streaming, with optional Brave search tools.

When BRAVE_API_KEY is set, the model is bound to the Brave tools
(``app.tools.brave.get_brave_tools``) and a manual tool-calling loop runs:
stream a turn, execute any tool calls, feed results back, repeat (max
``_MAX_TOOL_ROUNDS``). Without a key, tools are skipped and chat behaves
exactly as before. Text is buffered per turn so intermediate (pre-tool)
output is never streamed; the final answer is yielded as plain text.
"""
import logging
import time
from collections.abc import AsyncIterator

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool
from langchain_ollama import ChatOllama

from app.config import settings
from app.context import build_context_block
from app.tools.brave import get_brave_tools

_MAX_TOOL_ROUNDS = 3
_TOOL_GUIDANCE = (
    " You have Brave web search tools. Use brave_llm_context to ground "
    "factual/current questions in web content, and brave_web_search when "
    "you need links/snippets. Set freshness (pd/pw/pm/py or a date range) "
    "only when recency matters. Cite source URLs from tool results."
)

logger = logging.getLogger(__name__)


class _ChatOllama(ChatOllama):
    """ChatOllama that labels tool results with ``tool_name``.

    The ollama Python SDK's ``Message`` model has no ``tool_call_id`` field
    (only ``tool_name``), so ``_copy_messages`` silently drops the
    ``tool_call_id`` that langchain_ollama emits for tool messages. Models
    whose chat template requires a name or call ID on tool messages (e.g.
    muse-glimmer) then reject the follow-up request with
    ``tool message has no name or call ID`` (500); Gemma tolerates it.
    Emitting ``tool_name`` (from ``ToolMessage.name``) survives SDK
    validation and satisfies those templates.
    """

    def _convert_messages_to_ollama_messages(self, messages):
        converted = super()._convert_messages_to_ollama_messages(messages)
        for message, converted_message in zip(messages, converted):
            if isinstance(message, ToolMessage) and message.name:
                converted_message["tool_name"] = message.name
        return converted


_llm = _ChatOllama(model=settings.ollama_model, base_url=settings.ollama_base_url,
                   timeout=settings.ollama_timeout, streaming=True)


def get_llm() -> ChatOllama:
    """The shared LLM client."""
    return _llm


def get_tools() -> list[BaseTool]:
    """Brave tools if BRAVE_API_KEY is set, else [] (chat still works)."""
    try:
        return get_brave_tools()
    except RuntimeError:
        return []


def _content_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in content)
    return ""


async def stream_reply(message: str) -> AsyncIterator[str]:
    """Yield plain-text chunks for one user message, using tools if bound."""
    tools = get_tools()
    model = get_llm().bind_tools(tools) if tools else get_llm()
    by_name = {t.name: t for t in tools}
    messages = [SystemMessage(content=settings.system_prompt
                              + "\n\n" + build_context_block()
                              + (_TOOL_GUIDANCE if tools else "")),
                HumanMessage(content=message)]
    for _ in range(_MAX_TOOL_ROUNDS + 1):
        text_parts: list[str] = []
        tool_calls: list[dict] = []
        async for chunk in model.astream(messages):
            text = _content_text(getattr(chunk, "content", ""))
            if text:
                text_parts.append(text)
            for call in getattr(chunk, "tool_calls", None) or []:
                if call.get("id") and call.get("name"):
                    # Streaming chunks may repeat a call; keep the latest by id.
                    tool_calls = [c for c in tool_calls if c["id"] != call["id"]]
                    tool_calls.append(call)
        if not tool_calls:
            if "".join(text_parts):
                yield "".join(text_parts)
            return
        messages.append(AIMessage(content="".join(text_parts), tool_calls=tool_calls))
        for call in tool_calls:
            tool = by_name.get(call["name"])
            started = time.monotonic()
            logger.info("tool_call", extra={"tool": call["name"]})
            try:
                result = await tool.ainvoke(call["args"]) if tool else f"Unknown tool: {call['name']}"
            except Exception as exc:  # surface as tool output, let model recover
                logger.exception("tool_error", extra={
                    "tool": call["name"], "error_type": type(exc).__name__,
                    "duration_ms": round((time.monotonic() - started) * 1000)})
                result = f"Tool error: {exc}"
            else:
                logger.info("tool_done", extra={
                    "tool": call["name"],
                    "duration_ms": round((time.monotonic() - started) * 1000),
                    "result_chars": len(str(result))})
            messages.append(ToolMessage(content=str(result), tool_call_id=call["id"],
                                        name=call["name"], ))
    logger.warning("tool_loop_exceeded", extra={"max_rounds": _MAX_TOOL_ROUNDS})
    raise RuntimeError(f"Tool loop exceeded {_MAX_TOOL_ROUNDS} rounds")
