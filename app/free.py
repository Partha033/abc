"""Free mode: the browser listens and speaks, dialog.py decides. No API key."""
import secrets
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .dialog import Dialog

app = FastAPI()
PAGE = Path(__file__).resolve().parent.parent / "static" / "free.html"
calls: dict[str, Dialog] = {}
MAX_CALLS = 100


class Start(BaseModel):
    lang: str = "ta"


class Turn(BaseModel):
    session: str
    text: str = Field(min_length=1, max_length=300)


@app.get("/")
def index():
    return FileResponse(PAGE)


@app.post("/start")
def start(body: Start):
    if len(calls) >= MAX_CALLS:
        calls.pop(next(iter(calls)))
    sid = secrets.token_urlsafe(16)
    calls[sid] = Dialog(body.lang)
    return {"session": sid, "reply": calls[sid].greet()}


@app.post("/turn")
def turn(body: Turn):
    dialog = calls.get(body.session)
    if not dialog:
        raise HTTPException(404, "Call ended. Press Start call again.")
    return {"reply": dialog.reply(body.text)}
