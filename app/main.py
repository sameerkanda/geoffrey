"""HTTP SSE API: POST /chat streams JSON events over text/event-stream."""
import json
import uuid
from collections.abc import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from app import chat
from app.config import settings

app = FastAPI(title="geoffrey-muse", version="0.1.0")


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=20_000)


def sse(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "model": settings.ollama_model,
            "ollama_base_url": settings.ollama_base_url}


@app.post("/chat")
async def chat_endpoint(body: ChatRequest, request: Request):
    request_id = uuid.uuid4().hex

    async def events() -> AsyncIterator[str]:
        yield sse("meta", {"request_id": request_id, "model": settings.ollama_model})
        try:
            async for chunk in chat.stream_reply(body.message):
                if await request.is_disconnected():
                    return
                yield sse("token", {"request_id": request_id, "delta": chunk})
        except Exception as exc:  # Ollama down / model missing / timeout
            yield sse("error", {"request_id": request_id, "error": str(exc)})
            return
        yield sse("done", {"request_id": request_id, "finish_reason": "stop"})

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.exception_handler(Exception)
async def _unhandled(_: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"error": str(exc)})
