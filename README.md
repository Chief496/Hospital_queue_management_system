# Clinic Appointment Queue System (MVP)

A small Flask + SQLite clinic workflow prototype for a class project.

## Core features
1. Book appointments (patient name, phone, date/time, reason).
2. Today's appointment dashboard.
3. Check-in and automatically assign queue number.
4. Queue status control: Waiting → Serving → Completed (or Skipped).
5. Optional SMS notifications via Twilio (external service integration).

## Run locally
Requires Python 3.10+.
```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

## SMS configuration (optional)
Copy `.env.example` values into your environment (Flask does not automatically read .env; set them in terminal or install python-dotenv).
- `TWILIO_ACCOUNT_SID`
- `TWILIO_AUTH_TOKEN`
- `TWILIO_PHONE_NUMBER` (your Twilio sender number)

Without credentials the system uses demo mode and clearly reports SMS was not sent. Twilio account, verified recipient (on trial), sender number and SMS charges may be required. Never commit credentials.

## Automated tests
```bash
pip install -r requirements-dev.txt
pytest -v
```

## Limitations / safety
Educational prototype only, not a real clinic deployment. Use fictitious patients. It has no authentication, role-based access, backups, audit trail, privacy review, appointment conflict prevention, or clinical record functions. Before real use, add secure login, access controls, HTTPS, input validation, encryption, backups, audit logging, and review applicable privacy/health regulations.
