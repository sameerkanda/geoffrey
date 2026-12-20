"""LangChain -> Ollama streaming boilerplate."""
from collections.abc import AsyncIterator
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama

from app.config import settings

# Single shared client; ChatOllama is stateless per call.
_llm = ChatOllama(
    model=settings.ollama_model,
    base_url=settings.ollama_base_url,
    timeout=settings.ollama_timeout,
    streaming=True,
)

_PROMPT = ChatPromptTemplate.from_messages(
    [("system", "{system_prompt}"), ("human", "{message}")]
)


def get_llm() -> ChatOllama:
    """Overridable in tests (monkeypatch app.chat.get_llm)."""
    return _llm


async def stream_reply(message: str) -> AsyncIterator[str]:
    """Yield plain-text chunks for one user message."""
    chain = _PROMPT | get_llm()
    async for chunk in chain.astream(
        {"system_prompt": settings.system_prompt, "message": message}
    ):
        text = getattr(chunk, "content", "") or ""
        if isinstance(text, list):  # some models return content blocks
            text = "".join(
                b.get("text", "") if isinstance(b, dict) else str(b) for b in text
            )
        if text:
            yield text
