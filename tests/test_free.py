from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import config, dialog, free


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "f.db"))


def run(lang, turns):
    c = TestClient(free.app)
    sid = c.post("/start", json={"lang": lang}).json()["session"]
    return [c.post("/turn", json={"session": sid, "text": t}).json()["reply"] for t in turns]


def test_english_booking_then_cancel():
    out = run("en", ["tomorrow", "9 AM", "two people", "my name is Ravi",
                     "nine eight seven six five four three two one zero", "yes"])
    assert "Booking ID D" in out[-1]
    bid = out[-1].split("Booking ID ")[1].split(".")[0]
    out = run("en", ["cancel my booking", bid, "9876543210", "yes"])
    assert out[-1] == "Your booking is cancelled."


def test_tamil_booking():
    out = run("ta", ["நாளைக்கு", "மாலை 5 மணி", "ரெண்டு பேர்", "முருகன்",
                     "98765 43210", "ஆமா"])
    assert "booking ID D" in out[-1], out


def test_no_means_no_booking():
    out = run("en", ["tomorrow", "11", "3", "Ravi", "9876543210", "no, not correct"])
    assert "start again" in out[-1]


def test_dates_and_slots():
    today = date(2026, 12, 14)
    for text, want in [("day after tomorrow", 16), ("நாளை மறுநாள்", 16), ("Friday", 18),
                       ("20th", 20), ("December 25", 25), ("வெள்ளிக்கிழமை", 18)]:
        assert dialog.parse_date(text, today) == date(2026, 12, want), text
    assert dialog.parse_date("5th", today) == date(2027, 1, 5)
    free_slots = list(config.SLOTS)
    assert dialog.parse_slot("7 pm", free_slots) == "19:00"
    assert dialog.parse_slot("காலை ஏழு மணி", free_slots) == "07:00"
    assert dialog.parse_slot("7", free_slots) is None  # ambiguous, so ask again
    assert dialog.digits("double nine 8") == "998"
