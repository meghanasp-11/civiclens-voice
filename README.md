# CivicLens Voice

Speak a civic complaint in English, Hindi or Kannada. The agent confirms the location aloud, files a ticket, merges duplicates, and after the (simulated) city marks it fixed, calls the citizen back to confirm. Wards are ranked by fixes the citizen confirmed. All data is synthetic.

## Run
    docker compose up --build
Open http://localhost:8000 in Chrome or Edge. No API keys needed.

## How it works
- Voice in and out use the browser's built-in speech tools (free, no key). If the browser cannot listen, type or use the sample chips.
- Understanding is rule-based: issue words and landmark words in three scripts. No LLM, so nothing to pay for or lose.
- Flask backend, in-memory data, plain HTML and JS frontend.
- `POST /api/webhook/vaani` lets an external voice platform send a callback answer (`ticket_id`, `answer`).

## Limits
Browser speech accuracy varies with noise and accent, and some devices lack a Kannada voice. The agent never guesses a ward: it asks again, then asks you to type.

## Environment
No environment variables or keys are required. `.env.example` documents this. The app starts and shows its main screen with no `.env` file.

## Tests
    python -m unittest -v
