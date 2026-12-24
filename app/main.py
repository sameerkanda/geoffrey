"""HTTP SSE API: POST /chat streams JSON events over text/event-stream."""
import json
import logging
import time
import uuid
from collections.abc import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from app import chat
from app.config import settings
from app.logging_config import reset_request_id, set_request_id, setup_logging

setup_logging(settings.log_level)
logger = logging.getLogger(__name__)

app = FastAPI(title="geoffrey", version="0.1.0")


@app.on_event("startup")
async def _startup() -> None:
    logger.info("app_started", extra={
        "model": settings.ollama_model,
        "ollama_base_url": settings.ollama_base_url,
        "brave_enabled": bool(settings.brave_api_key),
    })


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
        token = set_request_id(request_id)
        started = time.monotonic()
        chars = 0
        try:
            logger.info("chat_start", extra={
                "model": settings.ollama_model, "message_chars": len(body.message)})
            yield sse("meta", {"request_id": request_id, "model": settings.ollama_model})
            async for chunk in chat.stream_reply(body.message):
                if await request.is_disconnected():
                    logger.info("chat_disconnected",
                                extra={"duration_ms": round((time.monotonic() - started) * 1000)})
                    return
                chars += len(chunk)
                yield sse("token", {"request_id": request_id, "delta": chunk})
        except Exception as exc:  # Ollama down / model missing / timeout
            logger.exception("chat_error", extra={
                "error_type": type(exc).__name__,
                "duration_ms": round((time.monotonic() - started) * 1000)})
            yield sse("error", {"request_id": request_id, "error": str(exc)})
            return
            logger.info("chat_done", extra={
                "duration_ms": round((time.monotonic() - started) * 1000),
                "chars_streamed": chars})
            yield sse("done", {"request_id": request_id, "finish_reason": "stop"})
        finally:
            reset_request_id(token)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.exception_handler(Exception)
async def _unhandled(_: Request, exc: Exception):
    logger.exception("unhandled_error", extra={"error_type": type(exc).__name__})
    return JSONResponse(status_code=500, content={"error": str(exc)})
