"""SQLite booking store. All limits are enforced here, never by the LLM."""
import re
import secrets
import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta

from . import config


class BookingError(Exception):
    """A rule was broken. The message is safe to hand back to the LLM."""


def _now() -> datetime:
    return datetime.now(config.TZ)


def _connect(path: str | None = None) -> sqlite3.Connection:
    con = sqlite3.connect(path or config.DB_PATH, timeout=10, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute(
        """CREATE TABLE IF NOT EXISTS bookings(
             id TEXT PRIMARY KEY, date TEXT, slot TEXT, devotees INTEGER,
             name TEXT, phone TEXT, status TEXT DEFAULT 'booked', created TEXT)"""
    )
    return con


def _check_date(day: str) -> date:
    try:
        d = date.fromisoformat(day)
    except (TypeError, ValueError):
        raise BookingError("Date must be YYYY-MM-DD.")
    today = _now().date()
    if not today <= d <= today + timedelta(days=config.BOOKING_DAYS_AHEAD):
        raise BookingError(
            f"Bookings are open from {today} to "
            f"{today + timedelta(days=config.BOOKING_DAYS_AHEAD)} only."
        )
    return d


def _is_past(d: date, slot: str) -> bool:
    now = _now()
    return d == now.date() and slot <= now.strftime("%H:%M")


def _phone(value: str) -> str:
    digits = re.sub(r"\D", "", str(value))
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    if len(digits) != 10:
        raise BookingError("Phone number must be 10 digits. Ask the caller again.")
    return digits


def _booked(con, day: str, slot: str) -> int:
    return con.execute(
        "SELECT COALESCE(SUM(devotees),0) FROM bookings "
        "WHERE date=? AND slot=? AND status='booked'",
        (day, slot),
    ).fetchone()[0]


def check_slots(date: str) -> dict:
    d = _check_date(date)
    with closing(_connect()) as con:
        free = [
            {"slot": s, "seats_left": cap - _booked(con, date, s)}
            for s, cap in config.SLOTS.items()
            if not _is_past(d, s) and cap > _booked(con, date, s)
        ]
    return {"date": date, "free_slots": free}


def book_darshan(date: str, slot: str, devotees: int, name: str, phone: str) -> dict:
    d = _check_date(date)
    if slot not in config.SLOTS or _is_past(d, slot):
        raise BookingError("That slot is not available. Call check_slots again.")
    try:
        devotees = int(devotees)
    except (TypeError, ValueError):
        raise BookingError("Number of devotees must be a number.")
    if not 1 <= devotees <= config.MAX_DEVOTEES_PER_BOOKING:
        raise BookingError(
            f"One booking allows 1 to {config.MAX_DEVOTEES_PER_BOOKING} devotees."
        )
    name = str(name).strip()
    if not name:
        raise BookingError("Name is missing.")
    phone = _phone(phone)

    with closing(_connect()) as con:
        # Lock before counting, so two callers cannot take the same last seats.
        con.execute("BEGIN IMMEDIATE")
        try:
            same = con.execute(
                "SELECT id FROM bookings WHERE date=? AND slot=? AND phone=? "
                "AND status='booked'",
                (date, slot, phone),
            ).fetchone()
            if same:
                con.execute("COMMIT")
                return {"booking_id": same["id"], "already_booked": True}
            left = config.SLOTS[slot] - _booked(con, date, slot)
            if devotees > left:
                raise BookingError(f"Only {left} seats left in that slot.")
            booking_id = "D" + "".join(secrets.choice("0123456789") for _ in range(6))
            con.execute(
                "INSERT INTO bookings(id,date,slot,devotees,name,phone,created) "
                "VALUES(?,?,?,?,?,?,?)",
                (booking_id, date, slot, devotees, name, phone, _now().isoformat()),
            )
            con.execute("COMMIT")
        except BaseException:
            con.execute("ROLLBACK")
            raise
    return {"booking_id": booking_id, "date": date, "slot": slot, "devotees": devotees}


def cancel_booking(booking_id: str, phone: str) -> dict:
    phone = _phone(phone)
    digits = re.sub(r"\D", "", str(booking_id))
    with closing(_connect()) as con:
        cur = con.execute(
            "UPDATE bookings SET status='cancelled' "
            "WHERE id=? AND phone=? AND status='booked'",
            ("D" + digits, phone),
        )
        if cur.rowcount == 0:
            raise BookingError("No active booking matches that ID and phone number.")
    return {"cancelled": "D" + digits}
