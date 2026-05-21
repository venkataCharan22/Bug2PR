"""WebSocket routes for real-time agent streaming."""

import json
import logging
from typing import Dict, List

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter()
logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages active WebSocket connections per project."""

    def __init__(self):
        # project_id -> list of active WebSocket connections
        self.active_connections: Dict[int, List[WebSocket]] = {}

    async def connect(self, project_id: int, websocket: WebSocket):
        await websocket.accept()
        if project_id not in self.active_connections:
            self.active_connections[project_id] = []
        self.active_connections[project_id].append(websocket)
        logger.info(f"WebSocket connected for project {project_id}")

    def disconnect(self, project_id: int, websocket: WebSocket):
        if project_id in self.active_connections:
            try:
                self.active_connections[project_id].remove(websocket)
            except ValueError:
                pass
            if not self.active_connections[project_id]:
                del self.active_connections[project_id]
        logger.info(f"WebSocket disconnected for project {project_id}")

    async def broadcast(self, project_id: int, message: dict):
        """Broadcast a JSON message to all connections for a project."""
        if project_id not in self.active_connections:
            return
        dead = []
        for ws in self.active_connections[project_id]:
            try:
                await ws.send_json(message)
            except Exception as e:
                logger.warning(f"Failed to send to WebSocket: {e}")
                dead.append(ws)
        for ws in dead:
            self.disconnect(project_id, ws)

    async def send_personal(self, websocket: WebSocket, message: dict):
        """Send a message to a specific connection."""
        try:
            await websocket.send_json(message)
        except Exception as e:
            logger.warning(f"Failed to send personal message: {e}")


# Singleton connection manager (shared with analysis routes)
manager = ConnectionManager()


@router.websocket("/agent-stream/{project_id}")
async def agent_stream(websocket: WebSocket, project_id: int):
    """
    WebSocket endpoint for real-time agent status updates.

    Messages emitted:
        {"type": "agent_update", "agent_name": str, "status": str, "progress": int}
        {"type": "analysis_complete", "report": dict, "progress": 100}
        {"type": "error", "message": str}
        {"type": "ping"}
    """
    await manager.connect(project_id, websocket)
    try:
        # Send initial connection acknowledgement
        await manager.send_personal(websocket, {
            "type": "connected",
            "project_id": project_id,
            "message": "WebSocket connected. Waiting for analysis...",
        })

        # Keep connection alive
        while True:
            try:
                data = await websocket.receive_text()
                payload = json.loads(data) if data else {}
                if payload.get("type") == "ping":
                    await manager.send_personal(websocket, {"type": "pong"})
            except WebSocketDisconnect:
                break
            except Exception:
                break

    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(project_id, websocket)
