"""Brave tools: Web Search and LLM Context (Answers skipped).

Only ``query`` and optional ``freshness`` are exposed to the model. Fixed
params cannot be changed by the AI: web ``safesearch=moderate``; LLM context
``safesearch=moderate``, ``operators_fallback=false``,
``enable_source_metadata=true``. Everything else uses Brave defaults.
POST JSON with ``Accept-Encoding: gzip`` (httpx decompresses transparently).
"""
import re
from typing import Any, Optional

import httpx
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field, field_validator

from app.config import settings

WEB_SEARCH_URL = "/res/v1/web/search"
LLM_CONTEXT_URL = "/res/v1/llm/context"
_FRESHNESS_RE = re.compile(r"^(pd|pw|pm|py|\d{4}-\d{2}-\d{2}to\d{4}-\d{2}-\d{2})$")


class _SearchInput(BaseModel):
    query: str = Field(..., min_length=1, max_length=400,
                       description="Search query (max 400 chars, 50 words).")
    freshness: Optional[str] = Field(
        default=None,
        description="Optional recency: 'pd' (24h), 'pw' (7d), 'pm' (31d), "
                    "'py' (365d), or 'YYYY-MM-DD to YYYY-MM-DD' as "
                    "'2022-04-01to2022-07-30'. Omit when recency is irrelevant.")

    @field_validator("query")
    @classmethod
    def _strip_query(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("query must not be blank")
        return v.strip()

    @field_validator("freshness")
    @classmethod
    def _check_freshness(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        if not _FRESHNESS_RE.match(v.strip()):
            raise ValueError("freshness must be pd/pw/pm/py or YYYY-MM-DD to YYYY-MM-DD")
        return v.strip()


def _headers(api_key: str) -> dict[str, str]:
    return {"Accept": "application/json", "Accept-Encoding": "gzip",
            "X-Subscription-Token": api_key}


def _payload(query: str, freshness: Optional[str], fixed: dict[str, Any]) -> dict:
    body: dict[str, Any] = {"q": query, **fixed}
    if freshness:
        body["freshness"] = freshness
    return body


async def _post(client: httpx.AsyncClient, url: str, api_key: str, body: dict) -> dict:
    try:
        resp = await client.post(url, json=body, headers=_headers(api_key))
        resp.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise RuntimeError(f"Brave API error {exc.response.status_code}: "
                           f"{exc.response.text[:300]}") from exc
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Brave API request failed: {exc}") from exc
    if not isinstance(resp.json(), dict):
        raise RuntimeError("Brave API returned unexpected response")
    return resp.json()



def _plain(text: Any) -> str:
    return re.sub(r"<[^>]+>", "", str(text or "")).strip()


def _format_web(data: dict) -> str:
    results = (data.get("web") or {}).get("results") or []
    if not results:
        return "No web results found."
    lines = []
    for r in results:
        head = f"- {r.get('title') or '(untitled)'}: {r.get('url') or ''}"
        if r.get("age"):
            head += f" ({r['age']})"
        lines.append(head)
        if r.get("description"):
            lines.append(f"  {_plain(r['description'])}")
    return "\n".join(lines)


def _format_context(data: dict) -> str:
    generic = (data.get("grounding") or {}).get("generic") or []
    if not generic:
        return "No LLM context found."
    sources = data.get("sources") or {}
    lines = []
    for item in generic:
        url = item.get("url") or ""
        meta = sources.get(url) or {}
        site = meta.get("site_name") or meta.get("hostname") or ""
        lines.append(f"- {item.get('title') or '(untitled)'}: {url}"
                     + (f" [{site}]" if site else ""))
        for snippet in item.get("snippets") or []:
            lines.append(f"  {_plain(snippet)}")
    return "\n".join(lines)


def _make(name, desc, url, fixed, fmt, api_key=None, http_client=None, base_url=None):
    key = api_key if api_key is not None else settings.brave_api_key
    base = (base_url or settings.brave_base_url).rstrip("/")

    async def _run(query: str, freshness: Optional[str] = None) -> str:
        if not key:
            raise RuntimeError("BRAVE_API_KEY is not set")
        client = http_client or httpx.AsyncClient(base_url=base, timeout=settings.brave_timeout)
        try:
            data = await _post(client, url, key, _payload(query, freshness, fixed))
        finally:
            if http_client is None:
                await client.aclose()
        return fmt(data)

    return StructuredTool.from_function(coroutine=_run, name=name,
                                        description=desc, args_schema=_SearchInput)


def make_brave_web_search_tool(**kwargs):
    return _make("brave_web_search",
                 "Brave Web Search: ranked results with titles, URLs and snippets.",
                 WEB_SEARCH_URL, {"safesearch": "moderate"}, _format_web, **kwargs)


def make_brave_llm_context_tool(**kwargs):
    return _make("brave_llm_context",
                 "Brave LLM Context: pre-extracted page content and source "
                 "metadata for grounding answers. Prefer over web search "
                 "when answering factual questions.",
                 LLM_CONTEXT_URL,
                 {"safesearch": "moderate", "operators_fallback": False,
                  "enable_source_metadata": True}, _format_context, **kwargs)


def get_brave_tools(**kwargs):
    if not (kwargs.get("api_key") or settings.brave_api_key):
        raise RuntimeError("BRAVE_API_KEY is not set")
    return [make_brave_web_search_tool(**kwargs), make_brave_llm_context_tool(**kwargs)]
