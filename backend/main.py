"""
backend/main.py - FastAPI server for the Tool-Use Demo.

Serves:
  API  ->  /api/*          (JSON + SSE streaming)
  UI   ->  /               (static frontend files)

Run with:
  uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
"""

import json
import os
import sys

import anthropic
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

load_dotenv()

# Allow tools.py (project root) to be imported from backend/
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import TOOL_SCHEMAS, execute_tool  # noqa: E402

# ─────────────────────────────────────────────
# App setup
# ─────────────────────────────────────────────

app = FastAPI(title="Claude Tool-Use Demo API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_async_client = anthropic.AsyncAnthropic(
    api_key=os.getenv("ANTHROPIC_API_KEY", ""),
)

SYSTEM_PROMPT = (
    "You are a helpful AI assistant with access to real-time tools. "
    "Always use the available tools to fetch accurate, up-to-date information before answering. "
    "Keep your final answer concise and well-structured."
)


# ─────────────────────────────────────────────
# Request / Response models
# ─────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str


# ─────────────────────────────────────────────
# API Routes
# ─────────────────────────────────────────────

@app.get("/api/health")
def health():
    key = os.getenv("ANTHROPIC_API_KEY", "")
    return {
        "status": "ok",
        "model": "claude-opus-4-8",
        "api_key_set": bool(key),
        "api_key_preview": f"...{key[-6:]}" if key else "NOT SET",
    }


@app.get("/api/tools")
def list_tools():
    return {
        "tools": [
            {"name": t["name"], "description": t["description"]}
            for t in TOOL_SCHEMAS
        ]
    }


@app.post("/api/chat")
async def chat(req: ChatRequest):
    """
    SSE streaming endpoint.

    Sends a stream of newline-delimited JSON events:
      {"type": "status",      "text": "..."}
      {"type": "tool_start",  "name": "...", "input": {...}}
      {"type": "tool_result", "name": "...", "input": {...}, "result": {...}}
      {"type": "text",        "content": "..."}
      {"type": "done"}
      {"type": "error",       "text": "..."}
    """
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise HTTPException(status_code=500, detail="ANTHROPIC_API_KEY not set")

    async def event_stream():
        def sse(data: dict) -> str:
            return f"data: {json.dumps(data)}\n\n"

        messages = [{"role": "user", "content": req.message}]
        yield sse({"type": "status", "text": "Claude is thinking..."})

        for iteration in range(10):
            try:
                response = await _async_client.messages.create(
                    model="claude-opus-4-8",
                    max_tokens=2048,
                    thinking={"type": "adaptive"},
                    output_config={"effort": "high"},
                    system=[{
                        "type": "text",
                        "text": SYSTEM_PROMPT,
                        "cache_control": {"type": "ephemeral"},
                    }],
                    tools=TOOL_SCHEMAS,
                    messages=messages,
                )
            except anthropic.AuthenticationError:
                yield sse({"type": "error", "text": "Invalid API key. Check your .env file."})
                return
            except anthropic.APIConnectionError as exc:
                yield sse({"type": "error", "text": f"Connection error: {exc}"})
                return
            except Exception as exc:
                yield sse({"type": "error", "text": str(exc)})
                return

            # Collect text blocks
            final_text = ""
            for block in response.content:
                if block.type == "text":
                    final_text = block.text

            # No more tool calls — send final text and finish
            if response.stop_reason == "end_turn":
                yield sse({"type": "text", "content": final_text})
                yield sse({"type": "done"})
                return

            if response.stop_reason != "tool_use":
                yield sse({"type": "text", "content": final_text})
                yield sse({"type": "done"})
                return

            # Emit any intermediate text
            if final_text:
                yield sse({"type": "partial_text", "content": final_text})

            tool_blocks = [b for b in response.content if b.type == "tool_use"]
            if not tool_blocks:
                yield sse({"type": "done"})
                return

            messages.append({"role": "assistant", "content": response.content})

            tool_results = []
            for tb in tool_blocks:
                yield sse({"type": "tool_start", "name": tb.name, "input": tb.input})

                result_str = execute_tool(tb.name, tb.input)
                try:
                    result_data = json.loads(result_str)
                except Exception:
                    result_data = {"raw": result_str}

                yield sse({
                    "type": "tool_result",
                    "name": tb.name,
                    "input": tb.input,
                    "result": result_data,
                })

                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tb.id,
                    "content": result_str,
                })

            messages.append({"role": "user", "content": tool_results})
            yield sse({"type": "status", "text": f"Analysing results (step {iteration + 2})..."})

        yield sse({"type": "done"})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


# ─────────────────────────────────────────────
# Serve frontend (must be last — catches all remaining routes)
# ─────────────────────────────────────────────

_frontend = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend"
)
app.mount("/", StaticFiles(directory=_frontend, html=True), name="frontend")
