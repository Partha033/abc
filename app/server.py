"""Web server for the browser test call."""
import asyncio
import logging
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

from . import config
from .pipeline import Call, make_client

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("voicebot")
app = FastAPI()
INDEX = Path(__file__).resolve().parent.parent / "static" / "index.html"
MAX_AUDIO = 1_000_000  # about 30 s of 16 kHz mono WAV


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.websocket("/ws")
async def ws(sock: WebSocket):
    # Stop other websites open in your browser from using your API credits.
    origin = sock.headers.get("origin")
    if origin and urlparse(origin).netloc != sock.headers.get("host"):
        await sock.close(code=1008)
        return
    await sock.accept()
    try:
        call = Call(make_client())
    except Exception as e:
        await sock.send_json({"type": "error", "text": str(e)})
        await sock.close()
        return

    async def say(text):
        await sock.send_json({"type": "bot", "text": text})
        try:
            audio = await asyncio.to_thread(call.speak, text)
        except Exception:
            log.exception("TTS failed")
            await sock.send_json({"type": "error", "text": "Voice output failed. See server log."})
            audio = ""
        await sock.send_json({"type": "audio", "data": audio})

    try:
        await say(config.GREETING)
        while True:
            msg = await sock.receive()
            if msg["type"] == "websocket.disconnect":
                break
            try:
                if msg.get("bytes"):
                    if len(msg["bytes"]) > MAX_AUDIO:
                        raise ValueError("Audio too long")
                    text = await asyncio.to_thread(call.transcribe, msg["bytes"])
                else:
                    text = (msg.get("text") or "").strip()[:500]
                if not text:
                    await sock.send_json({"type": "idle"})
                    continue
                await sock.send_json({"type": "user", "text": text})
                await say(await asyncio.to_thread(call.reply, text))
            except WebSocketDisconnect:
                raise
            except Exception:
                log.exception("turn failed")
                await sock.send_json({"type": "error", "text": "That turn failed. See server log."})
                await sock.send_json({"type": "idle"})
    except WebSocketDisconnect:
        pass
