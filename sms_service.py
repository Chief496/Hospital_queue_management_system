
import os
import requests
from dotenv import load_dotenv

load_dotenv()

ARKESEL_API_KEY = os.getenv("ARKESEL_API_KEY")
ARKESEL_SENDER_ID = os.getenv("ARKESEL_SENDER_ID")


def send_sms(to_phone, message):
    """Send an SMS using the Arkesel API."""

    if not ARKESEL_API_KEY or not ARKESEL_SENDER_ID:
        return "SMS not sent: Arkesel credentials are missing."

    params = {
        "action": "send-sms",
        "api_key": ARKESEL_API_KEY,
        "to": to_phone,
        "from": ARKESEL_SENDER_ID,
        "sms": message,
    }

    try:
        response = requests.get(
            "https://sms.arkesel.com/sms/api",
            params=params,
            timeout=20
        )

        response.raise_for_status()

        try:
            result = response.json()
        except ValueError:
            result = response.text

        return f"Arkesel API response: {result}"

    except requests.RequestException as error:
        return f"SMS sending error: {type(error).__name__}"
