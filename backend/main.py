from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from typing import List
from iLogger import Logger
from database import engine, Base
from routers import rag, eval, flows, node_types, data, lti, flow_config, auth

# Create Database tables (in a real scenario, use alembic for migrations)
Base.metadata.create_all(bind=engine)

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"✅ New WebSocket collection: {len(self.active_connections)} active")

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
            logger.info(f"❌ WebSocket disconnected: {len(self.active_connections)} remaining")

    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            await connection.send_json(message)

manager = ConnectionManager()
logger = Logger("MindFlow:backend")

app = FastAPI(title="Mindflow API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(rag.router, prefix="/api/rag", tags=["RAG"])
app.include_router(eval.router, prefix="/api/eval", tags=["Evaluation"])
app.include_router(flows.router, prefix="/api/flows", tags=["Flows"])
app.include_router(node_types.router, prefix="/api/nodeTypes", tags=["Node Types"])
app.include_router(data.router, prefix="/api", tags=["Data"])
app.include_router(auth.router, prefix="/api/auth", tags=["Auth"])
app.include_router(lti.router, prefix="/api/lti", tags=["LTI"])
app.include_router(flow_config.router, prefix="/api/flows", tags=["Flow Config"])

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Keep connection alive and wait for client messages if any
            data = await websocket.receive_text()
            # Echo back or handle client commands
            await websocket.send_json({"type": "info", "message": f"Message received: {data}"})
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        manager.disconnect(websocket)

@app.get("/")
def read_root():
    return {
        "message": "Mindflow API is running",
        "endpoints": {
            "GET /": "API Information",
            "GET /api/flows": "Get all flows",
            "POST /api/flows": "Create new flow",
            "GET /api/flows/{id}": "Get flow by ID",
            "PUT /api/flows/{id}": "Update flow",
            "DELETE /api/flows/{id}": "Delete flow",
            "GET /api/nodeTypes": "Get all node types",
            "POST /api/nodeTypes": "Create new node type",
            "GET /api/nodeTypes/{nodeType}": "Get node type by ID",
            "PUT /api/nodeTypes/{nodeType}": "Update node type",
            "DELETE /api/nodeTypes/{nodeType}": "Delete node type",
            "POST /api/posts": "Receive posts data",
            "POST /api/users": "Receive users data",
            "POST /api/comments": "Receive comments data",
            "POST /api/data": "Generic data endpoint",
            "GET /api/received": "View all received data",
            "DELETE /api/received": "Clear received data",
            "GET /api/auth/google/login": "Start Google OAuth login",
            "GET /api/auth/google/callback": "Google OAuth callback",
            "GET /api/auth/session": "Get current auth session",
            "POST /api/auth/logout": "Clear auth session",
            "GET /api/rag/documents": "Get uploaded documents",
            "POST /api/rag/upload": "Upload and process document",
            "POST /api/eval/evaluate": "Evaluate flow with LLM",
            "POST /api/lti/launch": "LTI 1.0 general login launch",
            "POST /api/lti/exercise/{id}": "LTI 1.0 exercise-specific launch",
            "POST /api/lti/submit-grade": "Submit grade back to LMS",
            "GET /api/lti/session": "Get current LTI session info",
            "GET /api/lti/credentials": "List LTI consumer credentials",
            "POST /api/lti/credentials": "Create new LTI credentials"
        }
    }
