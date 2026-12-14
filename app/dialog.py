"""Rule-based booking conversation in Tamil and English. No LLM, no API key."""
import re
from datetime import date, datetime, timedelta

from . import config, db

WEEKDAYS = [
    ("monday", "திங்கள்"), ("tuesday", "செவ்வாய்"), ("wednesday", "புதன்"),
    ("thursday", "வியாழன்"), ("friday", "வெள்ளி"), ("saturday", "சனி"),
    ("sunday", "ஞாயிறு"),
]
MONTHS = ["january", "february", "march", "april", "may", "june", "july",
          "august", "september", "october", "november", "december"]

# word -> number. Tamil script, Tanglish and English.
NUMBERS = {}
for n, words in enumerate([
    "zero oh பூஜ்யம் சைபர் ஜீரோ", "one ஒன்று ஒண்ணு ஒரு ஒருவர் onnu oru ஒன்",
    "two இரண்டு ரெண்டு இருவர் rendu டூ", "three மூன்று மூணு moonu த்ரீ",
    "four நான்கு நாலு naalu ஃபோர்", "five ஐந்து அஞ்சு anju ஃபைவ்",
    "six ஆறு aaru சிக்ஸ்", "seven ஏழு yezhu செவன்", "eight எட்டு ettu எய்ட்",
    "nine ஒன்பது ஒம்பது onbadhu நைன்", "ten பத்து pathu",
    "eleven பதினொரு பதினொன்று", "twelve பன்னிரண்டு பன்னெண்டு",
]):
    for w in words.split():
        NUMBERS[w] = n

YES = {"yes", "yeah", "correct", "ok", "okay", "confirm", "right", "sure",
       "ஆமா", "ஆமாம்", "ஆம்", "சரி", "ஓகே", "கரெக்ட்", "aama", "amam", "sari"}
NO = {"no", "not", "wrong", "இல்லை", "இல்ல", "வேண்டாம்", "தவறு", "தப்பு", "illa", "vendam"}

TEXT = {
    "ta": {
        "greet": f"வணக்கம், {config.TEMPLE_NAME}. எந்த தேதிக்கு darshan booking வேண்டும்?",
        "date": "எந்த தேதி? உதாரணமாக, நாளை அல்லது 20 தேதி.",
        "range": "இன்றிலிருந்து {n} நாட்களுக்குள் மட்டும் booking செய்யலாம். எந்த தேதி?",
        "full": "அந்த தேதியில் இடம் இல்லை. வேறு தேதி சொல்லுங்கள்.",
        "slot": "இந்த நேரங்கள் உள்ளன: {s}. எந்த நேரம்?",
        "count": "எத்தனை பேர்? அதிகபட்சம் {n}.",
        "name": "உங்கள் பெயர் என்ன?",
        "phone": "உங்கள் 10 இலக்க mobile number சொல்லுங்கள்.",
        "confirm": "{date}, {slot}, {count} பேர், பெயர் {name}, number {phone}. சரியா?",
        "yesno": "ஆமா அல்லது இல்லை என்று சொல்லுங்கள்.",
        "done": "Booking ஆகிவிட்டது. உங்கள் booking ID {id}. குறித்து வைத்துக் கொள்ளுங்கள். நன்றி.",
        "restart": "சரி, மறுபடியும் தொடங்கலாம். எந்த தேதி?",
        "cid": "உங்கள் booking ID எண்ணை சொல்லுங்கள்.",
        "cconfirm": "Booking {id} cancel செய்யலாமா?",
        "cdone": "Booking cancel ஆகிவிட்டது.",
        "kept": "சரி, cancel செய்யவில்லை.",
        "cfail": "அந்த ID, number-க்கு booking இல்லை.",
        "error": "அதை book செய்ய முடியவில்லை. மறுபடியும் தொடங்கலாம். எந்த தேதி?",
        "info": "கோவில் தினமும் காலை 6 முதல் 12:30 வரை, மாலை 4 முதல் 9 வரை திறந்திருக்கும். Booking இலவசம். பாரம்பரிய உடை அணிந்து, photo ID எடுத்து வாருங்கள்.",
    },
    "en": {
        "greet": f"Welcome to {config.TEMPLE_NAME}. Which date would you like darshan?",
        "date": "Which date? For example, tomorrow or the 20th.",
        "range": "We book up to {n} days ahead only. Which date?",
        "full": "No seats on that date. Please say another date.",
        "slot": "Available times are {s}. Which one?",
        "count": "How many people? Maximum {n}.",
        "name": "What is your name?",
        "phone": "Please say your 10 digit mobile number.",
        "confirm": "{date}, {slot}, {count} people, name {name}, number {phone}. Is that correct?",
        "yesno": "Please say yes or no.",
        "done": "Your booking is done. Booking ID {id}. Please note it down. Thank you.",
        "restart": "Okay, let us start again. Which date?",
        "cid": "Please say your booking ID number.",
        "cconfirm": "Shall I cancel booking {id}?",
        "cdone": "Your booking is cancelled.",
        "kept": "Okay, I have not cancelled it.",
        "cfail": "No booking matches that ID and number.",
        "error": "I could not book that. Let us start again. Which date?",
        "info": "The temple is open daily 6 AM to 12:30 PM and 4 to 9 PM. Booking is free. Wear traditional or modest clothing and carry a photo ID.",
    },
}


def words(text: str) -> list[str]:
    return [w for w in re.split(r"[\s,.?!;()\-]+", text.lower()) if w]


def digits(text: str) -> str:
    """Pull a digit string out of speech such as 'nine eight double four'."""
    out, repeat = "", 1
    for w in words(text):
        if w in ("double", "டபுள்"):
            repeat = 2
            continue
        if w.isdigit():
            piece = w
        elif w in NUMBERS and NUMBERS[w] <= 9:
            piece = str(NUMBERS[w])
        else:
            continue
        out += piece[0] * (repeat - 1) + piece
        repeat = 1
    return out


def parse_date(text: str, today: date) -> date | None:
    t = text.lower()
    w = words(t)
    if "day after tomorrow" in t or "மறுநாள்" in t or "marunaal" in t:
        return today + timedelta(2)
    if "tomorrow" in w or "naalaikku" in w or "naalaiku" in w or any(x.startswith("நாளை") for x in w):
        return today + timedelta(1)
    if "today" in w or any(x.startswith(("இன்று", "இன்னைக்கு", "innaiku")) for x in w):
        return today
    for i, (en, ta) in enumerate(WEEKDAYS):
        if en in w or any(x.startswith(ta) for x in w):
            return today + timedelta((i - today.weekday()) % 7)
    iso = re.search(r"\d{4}-\d{2}-\d{2}", t)
    if iso:
        try:
            return date.fromisoformat(iso.group())
        except ValueError:
            return None
    m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\b", t)
    if not m:
        return None
    day = int(m.group(1))
    month = next((i for i, name in enumerate(MONTHS, 1) if name in t), None)
    year, mon = today.year, month or today.month
    if (mon, day) < (today.month, today.day):
        if month:
            year += 1
        else:
            mon = mon % 12 + 1
            year += mon == 1
    try:
        return date(year, mon, day)
    except ValueError:
        return None


def parse_number(text: str) -> int | None:
    for w in words(text):
        m = re.match(r"\d+", w)
        if m:
            return int(m.group())
        if w in NUMBERS:
            return NUMBERS[w]
    return None


def parse_slot(text: str, free: list[str]) -> str | None:
    n = parse_number(text.replace(":00", " "))
    if n is None:
        return None
    t = text.lower()
    matches = [s for s in free if int(s[:2]) == n or int(s[:2]) % 12 == n % 12]
    if any(x in t for x in ("pm", "p.m", "evening", "night", "மாலை", "சாயங்காலம்", "இரவு")):
        matches = [s for s in matches if int(s[:2]) >= 12]
    elif any(x in t for x in ("am", "a.m", "morning", "காலை")) or n > 12:
        matches = [s for s in matches if int(s[:2]) == n or int(s[:2]) < 12]
    return matches[0] if len(matches) == 1 else None


def spoken_time(slot: str, lang: str) -> str:
    h, m = map(int, slot.split(":"))
    mins = f":{m:02d}" if m else ""
    if lang == "ta":
        return f"{'காலை' if h < 12 else 'மாலை'} {h % 12 or 12}{mins} மணி"
    return f"{h % 12 or 12}{mins} {'AM' if h < 12 else 'PM'}"


class Dialog:
    def __init__(self, lang: str = "ta"):
        self.lang = lang if lang in TEXT else "ta"
        self.reset()

    def reset(self):
        self.state, self.data = "date", {}

    def say(self, key: str, **kw) -> str:
        return TEXT[self.lang][key].format(**kw)

    def greet(self) -> str:
        return self.say("greet")

    def _ask_slot(self) -> str:
        times = ", ".join(spoken_time(s, self.lang) for s in self.data["free"])
        return self.say("slot", s=times)

    def reply(self, text: str) -> str:
        w = set(words(text))
        low = text.lower()
        if any(x in low for x in ("start again", "restart", "மறுபடியும் தொடங்க")):
            self.reset()
            return self.say("restart")
        if self.state in ("date", "done") and any(
            x in low for x in ("cancel", "ரத்து", "கேன்சல்")
        ):
            self.state, self.data = "cid", {}
            return self.say("cid")
        if self.state in ("date", "done") and any(
            x in low for x in ("timing", "dress", "open", "நேரம்", "உடை", "திறந்")
        ):
            return self.say("info")
        if self.state == "done":
            self.reset()
        return getattr(self, "_" + self.state)(text, w)

    def _date(self, text, w):
        today = datetime.now(config.TZ).date()
        d = parse_date(text, today)
        if not d:
            return self.say("date")
        try:
            free = db.check_slots(d.isoformat())["free_slots"]
        except db.BookingError:
            return self.say("range", n=config.BOOKING_DAYS_AHEAD)
        if not free:
            return self.say("full")
        self.data.update(date=d.isoformat(), free=[f["slot"] for f in free])
        self.state = "slot"
        return self._ask_slot()

    def _slot(self, text, w):
        slot = parse_slot(text, self.data["free"])
        if not slot:
            return self._ask_slot()
        self.data["slot"] = slot
        self.state = "count"
        return self.say("count", n=config.MAX_DEVOTEES_PER_BOOKING)

    def _count(self, text, w):
        n = parse_number(text)
        if not n or n > config.MAX_DEVOTEES_PER_BOOKING:
            return self.say("count", n=config.MAX_DEVOTEES_PER_BOOKING)
        self.data["count"] = n
        self.state = "name"
        return self.say("name")

    def _name(self, text, w):
        name = re.sub(r"^\s*(my name is|i am|என் பெயர்|என் பேரு|பெயர்)\s+", "", text,
                      flags=re.I).strip(" .!?")[:60]
        if not name:
            return self.say("name")
        self.data["name"] = name
        self.state = "phone"
        return self.say("phone")

    def _phone(self, text, w):
        number = digits(text)
        if len(number) == 12 and number.startswith("91"):
            number = number[2:]
        if len(number) != 10:
            return self.say("phone")
        self.data["phone"] = number
        if "booking_id" in self.data:
            self.state = "cconfirm"
            return self.say("cconfirm", id=" ".join(self.data["booking_id"]))
        self.state = "confirm"
        d = self.data
        return self.say("confirm", date=date.fromisoformat(d["date"]).strftime("%d-%m-%Y"),
                        slot=spoken_time(d["slot"], self.lang), count=d["count"],
                        name=d["name"], phone=" ".join(number))

    def _confirm(self, text, w):
        if w & NO:
            self.reset()
            return self.say("restart")
        if not w & YES:
            return self.say("yesno")
        d = self.data
        try:
            r = db.book_darshan(d["date"], d["slot"], d["count"], d["name"], d["phone"])
        except db.BookingError:
            self.reset()
            return self.say("error")
        self.state = "done"
        return self.say("done", id=" ".join(r["booking_id"]))

    def _cid(self, text, w):
        number = digits(text)
        if len(number) != 6:
            return self.say("cid")
        self.data["booking_id"] = number
        self.state = "phone"
        return self.say("phone")

    def _cconfirm(self, text, w):
        if w & NO:
            self.state = "done"
            return self.say("kept")
        if not w & YES:
            return self.say("yesno")
        self.state = "done"
        try:
            db.cancel_booking(self.data["booking_id"], self.data["phone"])
        except db.BookingError:
            return self.say("cfail")
        return self.say("cdone")
