# Temple darshan booking voice bot (Tamil + English)

Caller audio -> Sarvam speech-to-text -> Sarvam LLM with booking tools ->
Sarvam text-to-speech. Bookings are stored in SQLite.

The temple name, timings, slots and capacities are **samples**. Edit `app/config.py`.

## Free mode (no API key)

    python -m uvicorn app.free:app --port 8000

The browser does speech-to-text and text-to-speech, and `app/dialog.py` runs the
conversation by rules. It needs internet, because browser speech recognition
sends audio to the browser maker's servers. It only understands booking,
cancelling, and basic timing and dress code questions.

## Run it (Python 3.10+)

    python -m venv .venv
    source .venv/bin/activate          # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    cp .env.example .env               # add your SARVAM_API_KEY
    uvicorn app.server:app --port 8000

Open http://localhost:8000, press **Start call**, allow the microphone.
Headphones give the best results. You can also type instead of speaking.

Tests (no API key needed): `python -m pytest`

## Files

| File | What it does |
|---|---|
| app/config.py | Temple facts, slots, model names |
| app/prompt.py | System prompt, with today's date |
| app/db.py | Booking rules: capacity, dates, duplicates, cancellation |
| app/tools.py | check_slots, book_darshan, cancel_booking |
| app/pipeline.py | Speech-to-text, LLM tool loop, text-to-speech |
| app/server.py | WebSocket server |
| static/index.html | Microphone, turn detection, interruption |

## Not done yet

- **No phone number.** This is a browser test call. Phone calls need a telephony
  provider's audio streaming connected to `Call` in `app/pipeline.py`.
- **Not tried against the live Sarvam API.** Tests use a fake client.
- Replies are turn by turn, not streamed, so expect a pause before each answer.
- No login or rate limit. Keep it on your own machine until you add them.
- The caller-confirms-before-booking step is enforced by the prompt only.
- Cancellation is checked with booking ID and phone number, with no OTP.

## Before real use

Get the temple's written permission. Do not present this as an official booking
service without it. Booking data is personal data: restrict access to
`bookings.db` and delete old rows.
