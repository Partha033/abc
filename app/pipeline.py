"""Speech-to-text -> LLM with tools -> text-to-speech."""
import base64
import io
import re

from . import config
from .prompt import system_prompt
from .tools import TOOLS, run_tool

MAX_TOOL_ROUNDS = 5
MAX_HISTORY = 40
FALLBACK = "Sorry, மறுபடியும் சொல்ல முடியுமா?"


def make_client():
    import os

    from sarvamai import SarvamAI

    key = os.getenv("SARVAM_API_KEY")
    if not key:
        raise RuntimeError("Set SARVAM_API_KEY in .env")
    return SarvamAI(api_subscription_key=key, timeout=30)


class Call:
    """State for one phone call."""

    def __init__(self, client):
        self.client = client
        self.history = [{"role": "assistant", "content": config.GREETING}]

    def transcribe(self, wav: bytes) -> str:
        audio = io.BytesIO(wav)
        audio.name = "turn.wav"
        r = self.client.speech_to_text.transcribe(
            file=audio, model=config.STT_MODEL, mode="codemix"
        )
        return (r.transcript or "").strip()

    def reply(self, user_text: str) -> str:
        self.history.append({"role": "user", "content": user_text})
        self._trim()
        for _ in range(MAX_TOOL_ROUNDS):
            msg = self.client.chat.completions_v2(
                model=config.LLM_MODEL,
                messages=[{"role": "system", "content": system_prompt()}, *self.history],
                tools=TOOLS,
                tool_choice="auto",
                parallel_tool_calls=False,
                temperature=0.2,
                max_tokens=300,
            ).choices[0].message
            if not msg.tool_calls:
                text = (msg.content or "").strip() or FALLBACK
                self.history.append({"role": "assistant", "content": text})
                return text
            calls = [
                {"id": c.id, "type": "function",
                 "function": {"name": c.function.name, "arguments": c.function.arguments}}
                for c in msg.tool_calls
            ]
            self.history.append({"role": "assistant", "tool_calls": calls})
            for c in calls:
                self.history.append({
                    "role": "tool",
                    "tool_call_id": c["id"],
                    "content": run_tool(c["function"]["name"], c["function"]["arguments"]),
                })
        self.history.append({"role": "assistant", "content": FALLBACK})
        return FALLBACK

    def speak(self, text: str) -> str:
        """Return base64 WAV audio."""
        clean = re.sub(r"[*_#`]", "", text)[:2500]
        lang = "ta-IN" if re.search(r"[஀-௿]", clean) else "en-IN"
        r = self.client.text_to_speech.convert(
            text=clean,
            language_code=lang,
            model=config.TTS_MODEL,
            speaker=config.TTS_SPEAKER,
        )
        return "".join(r.audios[:1])

    def _trim(self):
        """Drop old turns, always cutting at a user message so tool pairs stay whole."""
        while len(self.history) > MAX_HISTORY:
            nxt = next(
                (i for i in range(1, len(self.history)) if self.history[i]["role"] == "user"),
                None,
            )
            if nxt is None:
                return
            del self.history[:nxt]
