"""Tool definitions the LLM sees, and the dispatcher that runs them."""
import json
import logging

from . import db

log = logging.getLogger("voicebot")


def _tool(tool_name, description, /, **props):
    return {
        "type": "function",
        "function": {
            "name": tool_name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": props,
                "required": list(props),
            },
        },
    }


_str = lambda d: {"type": "string", "description": d}

TOOLS = [
    _tool("check_slots", "List free darshan slots for a date.",
          date=_str("YYYY-MM-DD")),
    _tool("book_darshan",
          "Book darshan. Use only after reading all details back and hearing yes.",
          date=_str("YYYY-MM-DD"),
          slot=_str("A slot returned by check_slots, HH:MM 24-hour"),
          devotees={"type": "integer", "description": "Number of people"},
          name=_str("Caller's name"),
          phone=_str("10 digit mobile number")),
    _tool("cancel_booking", "Cancel a booking after the caller confirms.",
          booking_id=_str("Like D123456"),
          phone=_str("Mobile number used for the booking")),
]

_FUNCS = {
    "check_slots": db.check_slots,
    "book_darshan": db.book_darshan,
    "cancel_booking": db.cancel_booking,
}


def run_tool(name: str, arguments: str) -> str:
    try:
        result = _FUNCS[name](**json.loads(arguments or "{}"))
    except db.BookingError as e:
        result = {"error": str(e)}
    except (KeyError, TypeError, ValueError):
        result = {"error": "Bad tool call. Check the tool name and arguments."}
    except Exception:
        log.exception("tool %s failed", name)
        result = {"error": "Booking system is unavailable. Do not say it is booked."}
    return json.dumps(result, ensure_ascii=False)
