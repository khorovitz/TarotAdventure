import json
import os
import ssl
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


STORY_PATH = Path(__file__).with_name("original_big.json")
GEMINI_MODEL = "gemini-3.5-flash-lite"


def load_story():
    with STORY_PATH.open(encoding="utf-8") as story_file:
        story = json.load(story_file)

    if "scenes" not in story or "start" not in story["scenes"]:
        raise ValueError(f"{STORY_PATH.name} must contain a start scene.")
    return story


def generate_tarot_scene(card, story_context, chosen_action, destination_text):
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "AI stories are unavailable. Set the GEMINI_API_KEY environment "
            "variable to enable them; the offline story is still available."
        )
    try:
        import certifi
    except ImportError as error:
        raise RuntimeError(
            "Gemini needs the certifi package to verify HTTPS certificates. "
            "Install project dependencies with: python3 -m pip install -r requirements.txt"
        ) from error

    card_context = (
        f"{card['position']}: {card['title']} ({card['orientation']})\n"
        f"Meaning: {card['meaning']}"
    )
    request_body = {
        "systemInstruction": {
            "parts": [
                {
                    "text": (
                        "Continue an uplifting, imaginative interactive story. Let the "
                        "selected tarot card meaning influence what happens next, while "
                        "keeping the result open-ended and not presenting tarot as "
                        "certain predictions. Write one vivid paragraph of about 70 "
                        "words that ends with a clear situation for the next turn. "
                        "Do not include markdown."
                    )
                }
            ]
        },
        "contents": [
            {
                "parts": [
                    {
                        "text": (
                            f"Story so far:\n{story_context}\n\n"
                            f"The player's chosen action is: {chosen_action}\n"
                            f"The card drawn for this choice is:\n{card_context}\n\n"
                            f"Destination scene, if one is provided:\n{destination_text}\n\n"
                            "Let both the chosen action and card determine what happens "
                            "next. Write the next scene in one short paragraph."
                        )
                    }
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.9,
            "maxOutputTokens": 180,
        },
    }
    request = Request(
        (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{GEMINI_MODEL}:generateContent"
        ),
        data=json.dumps(request_body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
        method="POST",
    )
    try:
        ssl_context = ssl.create_default_context(cafile=certifi.where())
        with urlopen(request, timeout=15, context=ssl_context) as response:
            result = json.load(response)
    except HTTPError as error:
        raise RuntimeError(
            f"Gemini request failed with HTTP {error.code}. Check your key, model access, and quota."
        ) from error
    except URLError as error:
        if isinstance(error.reason, ssl.SSLCertVerificationError):
            raise RuntimeError(
                "Gemini's TLS certificate could not be verified. Update certifi "
                "with: python3 -m pip install --upgrade certifi"
            ) from error
        raise RuntimeError(f"Could not connect to Gemini: {error.reason}") from error
    except TimeoutError as error:
        raise RuntimeError("Gemini request timed out after 15 seconds.") from error
    except json.JSONDecodeError as error:
        raise RuntimeError("Gemini returned an invalid response.") from error

    candidates = result.get("candidates", [])
    parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
    prologue = "\n".join(
        part["text"] for part in parts if isinstance(part.get("text"), str)
    )
    if not prologue.strip():
        raise RuntimeError("Gemini returned an empty story scene.")
    return prologue.strip()
