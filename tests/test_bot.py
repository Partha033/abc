from datetime import datetime, timedelta
from types import SimpleNamespace as NS
import json

import pytest
from fastapi.testclient import TestClient

from app import config, db, pipeline, server


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "t.db"))


def tomorrow():
    return (datetime.now(config.TZ) + timedelta(1)).date().isoformat()


def test_book_and_cancel():
    r = db.book_darshan(tomorrow(), "09:00", 2, "Ravi", "+91 98765 43210")
    with pytest.raises(db.BookingError):
        db.cancel_booking(r["booking_id"], "9000000000")
    assert db.cancel_booking(r["booking_id"], "9876543210")


def test_duplicate_is_not_booked_twice():
    a = db.book_darshan(tomorrow(), "09:00", 2, "Ravi", "9876543210")
    b = db.book_darshan(tomorrow(), "09:00", 2, "Ravi", "9876543210")
    assert b == {"booking_id": a["booking_id"], "already_booked": True}


def test_capacity_and_limits(monkeypatch):
    monkeypatch.setattr(config, "SLOTS", {"09:00": 3})
    db.book_darshan(tomorrow(), "09:00", 3, "A", "9876543210")
    assert db.check_slots(tomorrow())["free_slots"] == []
    with pytest.raises(db.BookingError):
        db.book_darshan(tomorrow(), "09:00", 1, "B", "9876543211")
    for bad in [("2020-01-01", "09:00", 1), (tomorrow(), "03:00", 1), (tomorrow(), "09:00", 99)]:
        with pytest.raises(db.BookingError):
            db.book_darshan(*bad, "B", "9876543211")


class FakeClient:
    """Stands in for Sarvam: the LLM asks for one tool, then answers."""

    def __init__(self):
        self.turn = 0
        self.chat = NS(completions_v2=self._llm)
        self.speech_to_text = NS(transcribe=lambda **k: NS(transcript="naalaikku slot irukka"))
        self.text_to_speech = NS(convert=lambda **k: NS(audios=["QUJD"]))

    def _llm(self, **kw):
        self.turn += 1
        if self.turn == 1:
            call = NS(id="c1", function=NS(name="check_slots",
                                           arguments=json.dumps({"date": tomorrow()})))
            msg = NS(content=None, tool_calls=[call])
        else:
            assert "free_slots" in kw["messages"][-1]["content"]
            msg = NS(content="இருக்கு. 7 AM or 9 AM?", tool_calls=None)
        return NS(choices=[NS(message=msg)])


def test_full_voice_turn_over_websocket(monkeypatch):
    monkeypatch.setattr(server, "make_client", FakeClient)
    with TestClient(server.app).websocket_connect("/ws") as ws:
        assert ws.receive_json()["text"] == config.GREETING
        assert ws.receive_json()["type"] == "audio"
        ws.send_bytes(b"RIFFfake")
        assert ws.receive_json() == {"type": "user", "text": "naalaikku slot irukka"}
        assert "7 AM" in ws.receive_json()["text"]
        assert ws.receive_json()["data"] == "QUJD"


def test_trim_keeps_tool_pairs():
    call = pipeline.Call(client=None)
    for i in range(30):
        call.history += [{"role": "user", "content": str(i)},
                         {"role": "assistant", "tool_calls": []},
                         {"role": "tool", "content": "{}"}]
    call._trim()
    assert call.history[0]["role"] == "user" and len(call.history) <= pipeline.MAX_HISTORY
