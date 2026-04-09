"""
Chat WebSocket Route

Single WebSocket endpoint that handles the full chat lifecycle:

  ws://host/api/v1/chat/ws

Message flow (client → server):
  {"type": "message", "content": "What is Tesla's moat?", "session_id": "..."}

Server → client message types:
  {"type": "intent",          "intent": "research"}
  {"type": "thinking"}
  {"type": "agent_start",     "agent": "research",  "label": "🔍 Researching…"}
  {"type": "agent_done",      "agent": "research"}
  {"type": "agent_failed",    "agent": "research",  "error": "…"}
  {"type": "reply",           "content": "…",       "sources": […]}
  {"type": "result",          "data": {full workflow result}}
  {"type": "error",           "content": "…"}
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from typing import Any, Dict

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from api.dependencies import get_smart_orchestrator
from src.core.cost_tracker import get_tracker
from src.core.ingest import _sanitize_for_json as _sanitize

logger = logging.getLogger(__name__)
router = APIRouter()

# Agent display metadata
AGENT_META = {
    "research":     {"label": "Researching",     "emoji": "🔍"},
    "analyst":      {"label": "Analysing",        "emoji": "📊"},
    "fact_checker": {"label": "Fact-checking",    "emoji": "✅"},
    "visualizer":   {"label": "Visualising",      "emoji": "📈"},
    "writer":       {"label": "Writing report",   "emoji": "✍️"},
}


async def _send(ws: WebSocket, payload: Dict[str, Any]) -> None:
    try:
        await ws.send_text(json.dumps(payload))
    except Exception as exc:
        logger.warning(f"WS send failed ({payload.get('type')}): {exc}")


# ---------------------------------------------------------------------------
# WebSocket endpoint
# ---------------------------------------------------------------------------

@router.websocket("/chat/ws")
async def chat_ws(websocket: WebSocket):
    await websocket.accept()
    logger.info("Chat WS connected")

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await _send(websocket, {"type": "error", "content": "Invalid JSON"})
                continue

            if msg.get("type") != "message":
                continue

            content: str = (msg.get("content") or "").strip()
            session_id: str = msg.get("session_id") or str(uuid.uuid4())

            if not content:
                continue

            await _handle_message(websocket, content, session_id)

    except WebSocketDisconnect:
        logger.info("Chat WS disconnected")
    except Exception as exc:
        logger.error(f"Chat WS error: {exc}")
        await _send(websocket, {"type": "error", "content": str(exc)})


# ---------------------------------------------------------------------------
# Message handler — delegates everything to SmartOrchestrator
# ---------------------------------------------------------------------------

async def _handle_message(ws: WebSocket, content: str, session_id: str) -> None:
    try:
        smart = get_smart_orchestrator()
    except RuntimeError as exc:
        await _send(ws, {"type": "error", "content": str(exc), "session_id": session_id})
        return

    async def on_event(payload: dict) -> None:
        await _send(ws, payload)

    await smart.run(content, session_id=session_id, on_event=on_event)


# ---------------------------------------------------------------------------
# Path 1 — Simple: LLM-only reply (greeting / casual / general knowledge)
# ---------------------------------------------------------------------------

async def _handle_simple(ws, content, session_id, llm) -> None:
    await _send(ws, {"type": "thinking"})
    try:
        if llm:
            prompt = (
                "You are IntelliResearch, a helpful AI research assistant. "
                "Answer the user's message clearly and concisely. "
                "If it's a greeting, reply warmly. "
                "If it's a general knowledge question, answer directly.\n\n"
                f"User: {content}"
            )
            response = await asyncio.to_thread(llm.invoke, prompt)
            reply = response.content if hasattr(response, "content") else str(response)
        else:
            reply = "Hello! I'm IntelliResearch. Ask me anything — a quick question or a full research task."

        await _send(ws, {"type": "reply", "content": reply, "session_id": session_id})
    except Exception as exc:
        await _send(ws, {"type": "error", "content": str(exc)})


# ---------------------------------------------------------------------------
# Path 2 — Document: RAG-only answer (factual lookup from knowledge base)
# ---------------------------------------------------------------------------

async def _handle_document(ws, content, session_id, service) -> None:
    await _send(ws, {"type": "thinking"})
    try:
        retriever = getattr(service.orchestrator, "retriever", None) if service else None

        if retriever:
            result = await asyncio.to_thread(retriever.retrieve_with_answer, content)
            answer = result.get("answer", "")
            sources = result.get("sources", [])
        elif service:
            # No RAG available — fall back to LLM
            llm = service.orchestrator.llm_provider.get_llm()
            response = await asyncio.to_thread(llm.invoke, content)
            answer = response.content if hasattr(response, "content") else str(response)
            sources = []
        else:
            answer = "Service unavailable."
            sources = []

        await _send(ws, {
            "type": "reply",
            "content": answer,
            "sources": sources,
            "session_id": session_id,
        })
    except Exception as exc:
        logger.error(f"Document handler error: {exc}")
        await _send(ws, {"type": "error", "content": str(exc)})


# ---------------------------------------------------------------------------
# Path 3 — Research: full multi-agent pipeline with live agent cards
# ---------------------------------------------------------------------------

async def _handle_research(ws, content, session_id, service) -> None:
    if not service:
        await _send(ws, {"type": "error", "content": "Research service unavailable."})
        return

    # Notify each agent start before the blocking workflow run.
    # We do this by monkey-patching each node callable to emit WS events.
    orchestrator = service.orchestrator
    tracker = get_tracker()
    tracker.start_session(session_id)

    # Wrap each agent node to emit WS progress messages
    original_callables = {
        "research":     orchestrator._run_research,
        "analyst":      orchestrator._run_analyst,
        "fact_checker": orchestrator._run_fact_checker,
        "visualizer":   orchestrator._run_visualizer,
        "writer":       orchestrator._run_writer,
    }

    # Capture the running loop BEFORE entering the thread pool
    loop = asyncio.get_running_loop()

    def make_wrapper(agent_name: str, original_fn):
        meta = AGENT_META.get(agent_name, {"label": agent_name, "emoji": "🤖"})

        def wrapper(state):
            asyncio.run_coroutine_threadsafe(
                _send(ws, {
                    "type": "agent_start",
                    "agent": agent_name,
                    "label": f"{meta['emoji']} {meta['label']}…",
                    "session_id": session_id,
                }),
                loop,
            )
            try:
                result = original_fn(state)
                asyncio.run_coroutine_threadsafe(
                    _send(ws, {
                        "type": "agent_done",
                        "agent": agent_name,
                        "session_id": session_id,
                    }),
                    loop,
                )
                return result
            except Exception as exc:
                asyncio.run_coroutine_threadsafe(
                    _send(ws, {
                        "type": "agent_failed",
                        "agent": agent_name,
                        "error": str(exc),
                        "session_id": session_id,
                    }),
                    loop,
                )
                raise

        return wrapper

    # Patch node methods temporarily
    for name, fn in original_callables.items():
        setattr(orchestrator, f"_run_{name}", make_wrapper(name, fn))

    try:
        # Run the workflow in a thread so the event loop stays responsive
        final_state = await loop.run_in_executor(
            None,
            lambda: orchestrator.run(content, session_id=session_id),
        )

        cost = tracker.end_session(session_id)

        # Extract + sanitize (workflow state may contain numpy/datetime objects)
        report_data   = _sanitize((final_state.get("report") or {}).get("result", {}))
        research_data = _sanitize((final_state.get("research_results") or {}).get("result", {}))
        analysis_data = _sanitize((final_state.get("analysis_results") or {}).get("result", {}))
        fact_data     = _sanitize((final_state.get("fact_check_results") or {}).get("result", {}))

        await _send(ws, {
            "type": "result",
            "session_id": session_id,
            "status": final_state.get("status", "completed"),
            "report": report_data,
            "research": research_data,
            "analysis": analysis_data,
            "fact_check": fact_data,
            "cost_summary": cost.to_dict() if cost else {},
        })

    except Exception as exc:
        logger.error(f"Research WS error: {exc}")
        tracker.end_session(session_id)
        await _send(ws, {"type": "error", "content": str(exc), "session_id": session_id})
    finally:
        # Restore original methods
        for name, fn in original_callables.items():
            setattr(orchestrator, f"_run_{name}", fn)
