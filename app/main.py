from __future__ import annotations

import asyncio
import json

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from app.auth import LoginRequest, authenticate
from app.config import settings
from app.models import ApprovalDecision, StartWorkflowRequest
from app.orchestrator import WorkflowOrchestrator
from app.persistence import WorkflowStore
from app.users import list_users

store = WorkflowStore(settings.absolute_database_path())
orchestrator = WorkflowOrchestrator(settings, store)

app = FastAPI(title="Agent Command Center Phase 1")
app.mount("/static", StaticFiles(directory=settings.repo_root / "app" / "static"), name="static")


@app.get("/", response_class=HTMLResponse)
def canvas() -> str:
    return (settings.repo_root / "app" / "templates" / "index.html").read_text()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "app": settings.app_name}


@app.get("/users")
def users() -> list[dict]:
    return [user.model_dump() for user in list_users()]


@app.post("/auth/login")
def login(payload: LoginRequest) -> dict[str, bool | str]:
    return {"authenticated": authenticate(payload.username, payload.password), "mode": "demo"}


@app.post("/api/workflows")
def start_workflow(payload: StartWorkflowRequest, background_tasks: BackgroundTasks) -> dict:
    run = orchestrator.create_run(payload)
    background_tasks.add_task(orchestrator.run_until_approval, run.id)
    return run.model_dump()


@app.get("/api/workflows")
def workflows() -> list[dict]:
    return [run.model_dump() for run in store.list_runs()]


@app.get("/api/workflows/{run_id}")
def workflow(run_id: str) -> dict:
    try:
        return store.get_run(run_id).model_dump()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Workflow run not found") from exc


@app.post("/api/workflows/{run_id}/approve")
async def approve(run_id: str, decision: ApprovalDecision) -> dict:
    try:
        run = await orchestrator.continue_after_approval(run_id, decision)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Workflow run not found") from exc
    return run.model_dump()


@app.get("/api/workflows/{run_id}/events")
def events(run_id: str) -> dict:
    try:
        return {"events": [event.model_dump() for event in store.get_run(run_id).events]}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Workflow run not found") from exc


@app.get("/api/workflows/{run_id}/stream")
async def stream(run_id: str) -> StreamingResponse:
    async def generator():
        seen = 0
        while True:
            try:
                run = store.get_run(run_id)
            except KeyError:
                yield "event: error\ndata: {\"detail\":\"Workflow run not found\"}\n\n"
                return
            events = run.events[seen:]
            for event in events:
                yield f"data: {json.dumps(event.model_dump())}\n\n"
            seen = len(run.events)
            if run.status in {"completed", "blocked", "failed", "rejected"}:
                return
            await asyncio.sleep(1)

    return StreamingResponse(generator(), media_type="text/event-stream")
