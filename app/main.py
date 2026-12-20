import secrets
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from psycopg.errors import UniqueViolation
from pydantic import BaseModel, Field

from app import db as db
from app.config import settings
from app.poller import poll_once

app = FastAPI(title="AI customer support")
security = HTTPBasic(auto_error=False)

def require_login(
    credentials: Annotated[HTTPBasicCredentials | None, Depends(security)],
) ->None:
    password = settings.dashboard_password.get_secret_value()
    valid = (
        credentials is not None
        and bool(password)
        and secrets.compare_digest(credentials.username.encode(), settings.dashboard_username.encode())
        and secrets.compare_digest(credentials.password.encode(), password.encode())
    )
    if not valid:
        raise HTTPException(
            status_code=401,
            detail="Wrong username or password",
            headers={"WWW-Authenticate": "Basic"},
 )

class EntryUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1)
api = APIRouter(prefix="/api", dependencies=[Depends(require_login)])

@api.get("/login")
def login() -> dict[str, bool]:
    return {"ok": True}

@api.get("/events")
def events() -> list[dict]:
    return db.list_events()

@api.get("/tickets")
def tickets() -> list[dict]:
    return db.list_tickets()

@api.get("/tickets/{ticket_id}/messages")
def ticket_messages(ticket_id: int) -> list[dict]:
    return db.list_messages(ticket_id)

@api.get("/knowledge-base")
def knowledge_base() -> list[dict]:
    return db.list_knowledge_base()

@api.put("/knowledge-base/{entry_id}")
def update_entry(entry_id: int, update: EntryUpdate) -> dict:
    try:
        entry = db.update_knowledge_base_entry(entry_id, update.title, update.content)
    except UniqueViolation as error:
        raise HTTPException(
            status_code=409, detail="Another entry in this section already has that title."
        ) from error
    if entry is None:
        raise HTTPException(status_code=404, detail="Knowledge-base entry not found")
    return entry

@api.post("/poll")
def poll() -> dict[str, int]:
    return {"messages": poll_once()}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}

app.include_router(api)

dashboard = Path(__file__).resolve().parent.parent / "dashboard"
if dashboard.is_dir():
    app.mount("/", StaticFiles(directory=dashboard, html=True), name="dashboard")