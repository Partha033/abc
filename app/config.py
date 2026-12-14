"""Everything temple-specific lives here. All values are SAMPLES: replace them."""
import os
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()

TZ = ZoneInfo("Asia/Kolkata")

TEMPLE_NAME = "Sri Sample Temple"
# Darshan slot start times (24h) and how many devotees each slot can take.
SLOTS = {"07:00": 50, "09:00": 50, "11:00": 50, "17:00": 50, "19:00": 50}
BOOKING_DAYS_AHEAD = 14
MAX_DEVOTEES_PER_BOOKING = 6

FACTS = """\
Temple is open every day, 6 AM to 12:30 PM and 4 PM to 9 PM.
Darshan booking is free. No payment is taken on this call.
Dress code: traditional or modest clothing.
Devotees should arrive 15 minutes before the slot and carry a photo ID."""

# Real phone number staff answer. Leave empty until you have one.
STAFF_PHONE = os.getenv("STAFF_PHONE", "")

LLM_MODEL = os.getenv("LLM_MODEL", "sarvam-105b-conversations")
STT_MODEL = os.getenv("STT_MODEL", "saaras:v4")
TTS_MODEL = os.getenv("TTS_MODEL", "bulbul:v3")
TTS_SPEAKER = os.getenv("TTS_SPEAKER", "kavitha")
DB_PATH = os.getenv("DB_PATH", "bookings.db")

GREETING = (
    f"வணக்கம், {TEMPLE_NAME}. நான் AI booking assistant. "
    "இந்த call record ஆகலாம். Darshan booking-க்கு எப்படி உதவலாம்?"
)
