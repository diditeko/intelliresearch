"""
WebSocket Connection Manager

Manages active WebSocket connections and broadcasts
real-time agent progress updates to connected clients.

Usage (in a route):
    manager = ConnectionManager()

    @router.websocket("/ws/research/{session_id}")
    async def research_ws(websocket: WebSocket, session_id: str):
        await manager.connect(websocket, session_id)
        try:
            while True:
                await websocket.receive_text()  # keep-alive
        except WebSocketDisconnect:
            manager.disconnect(websocket, session_id)
"""

import json
import logging
from typing import Dict, List

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """
    Manages active WebSocket connections keyed by session_id.

    Multiple clients can subscribe to the same session
    (e.g. browser tab + mobile).
    """

    def __init__(self):
        # session_id → list of active WebSocket connections
        self._connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, session_id: str) -> None:
        """Accept a new WebSocket connection and register it."""
        await websocket.accept()
        self._connections.setdefault(session_id, []).append(websocket)
        logger.info(f"WS connected: session={session_id[:8]} total={len(self._connections[session_id])}")

    def disconnect(self, websocket: WebSocket, session_id: str) -> None:
        """Remove a disconnected WebSocket."""
        conns = self._connections.get(session_id, [])
        if websocket in conns:
            conns.remove(websocket)
        if not conns:
            self._connections.pop(session_id, None)
        logger.info(f"WS disconnected: session={session_id[:8]}")

    async def send_progress(
        self,
        session_id: str,
        agent: str,
        status: str,
        message: str = "",
        data: dict = None,
    ) -> None:
        """
        Broadcast an agent progress update to all subscribers of a session.

        Args:
            session_id: Target session UUID
            agent: Agent name (e.g. "research", "analyst")
            status: "started" | "completed" | "failed"
            message: Human-readable status message
            data: Optional extra payload
        """
        payload = {
            "type": "agent_progress",
            "session_id": session_id,
            "agent": agent,
            "status": status,
            "message": message,
            "data": data or {},
        }
        await self._broadcast(session_id, payload)

    async def send_completed(
        self,
        session_id: str,
        report_preview: str = "",
    ) -> None:
        """Notify clients that the full workflow has completed."""
        await self._broadcast(session_id, {
            "type": "workflow_completed",
            "session_id": session_id,
            "report_preview": report_preview[:300],
        })

    async def send_error(self, session_id: str, error: str) -> None:
        """Notify clients that the workflow failed."""
        await self._broadcast(session_id, {
            "type": "workflow_error",
            "session_id": session_id,
            "error": error,
        })

    async def _broadcast(self, session_id: str, payload: dict) -> None:
        """Send JSON payload to all connections for a session."""
        conns = list(self._connections.get(session_id, []))
        if not conns:
            return

        dead: List[WebSocket] = []
        message = json.dumps(payload)

        for ws in conns:
            try:
                await ws.send_text(message)
            except Exception as e:
                logger.warning(f"WS send failed (session={session_id[:8]}): {e}")
                dead.append(ws)

        # Prune dead connections
        for ws in dead:
            self.disconnect(ws, session_id)

    def active_sessions(self) -> List[str]:
        """Return list of session_ids with active connections."""
        return list(self._connections.keys())

    def connection_count(self, session_id: str) -> int:
        """Return number of active connections for a session."""
        return len(self._connections.get(session_id, []))


# Singleton instance — import this in routes
manager = ConnectionManager()
