# geoffrey

AI butler for personal and home use

FastAPI + LangChain (`langchain_ollama` → `gemma4:26b-mlx`) boilerplate.
`POST /chat` streams a reply as Server-Sent Events with JSON payloads.

## Run (Docker)

```bash
ollama pull gemma4:26b-mlx          # on the host — MLX needs Apple Silicon host
cp .env.example .env
docker compose up --build           # app on http://localhost:8000
curl -N http://localhost:8000/health
```

Locally instead: `pip install -r requirements.txt && uvicorn app.main:app`
(set `OLLAMA_BASE_URL=http://localhost:11434`).

## SSE format

`POST /chat` with `{"message": "..."}` returns `text/event-stream`:

```
event: meta
data: {"request_id": "...", "model": "gemma4:26b-mlx"}

event: token
data: {"request_id": "...", "delta": "Hello"}

event: done
data: {"request_id": "...", "finish_reason": "stop"}
```

On failure an `event: error` with `{"request_id": ..., "error": "..."}` is sent
instead of `done`. Example:

```bash
curl -N -X POST localhost:8000/chat -H 'Content-Type: application/json' \
  -d '{"message": "Say hi"}'
```

## Logging

The app logs structured JSON (one object per line) to stdout — no new
dependencies. Each `POST /chat` gets a `request_id` attached to all its log
lines (`chat_start`, `tool_call`/`tool_done`, `chat_done`/`chat_error` with
durations). Message content, replies, and tool results are never logged.
Control verbosity with `LOG_LEVEL` (`DEBUG`/`INFO`/`WARNING`/`ERROR`).

```bash
docker compose logs -f app                       # raw JSON stream
docker compose --profile logs up                 # Dozzle UI at http://localhost:8888
```

## Brave search tools

`app/tools/brave.py` provides two LangChain `StructuredTool`s: `brave_web_search` and `brave_llm_context`
(via `get_brave_tools()`). Only `query` and optional `freshness`
(`pd`/`pw`/`pm`/`py` or `YYYY-MM-DD to YYYY-MM-DD`) are model-controllable;
`safesearch=moderate` is always forced, and LLM Context also forces
`operators_fallback=false`, `enable_source_metadata=true`. Requests are
POST JSON with `Accept-Encoding: gzip`. Set `BRAVE_API_KEY` in `.env`
(Search plan; mind Brave's rate limits/usage pricing). When set, `POST /chat`
binds these tools to the model and runs a tool-calling loop (max 3 rounds);
without a key, `/chat` behaves as plain streaming chat.
