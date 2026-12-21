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

Locally instead: `pip install -r requirements-dev.txt && uvicorn app.main:app`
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

## Tests

```bash
pytest -q   # fakes the LLM; no Ollama needed
```
