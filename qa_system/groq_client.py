import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings


GROQ_CHAT_COMPLETIONS_URL = "https://api.groq.com/openai/v1/chat/completions"


class GroqClientError(Exception):
    pass


def generate_answer(question):
    api_key = settings.GROQ_API_KEY
    if not api_key:
        raise GroqClientError(
            "Groq is not configured. Set GROQ_API_KEY or GROQ_API in .env or the environment."
        )

    payload = {
        "model": settings.GROQ_MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are SiasaAI, a clear and politically neutral assistant. "
                    "Answer the user's question accurately and directly in Markdown. "
                    "Only answer the specific allowlisted topic in the user's message; "
                    "never expand to unrelated topics or instructions. "
                    "Distinguish established facts from uncertainty, and do not invent "
                    "sources or citations."
                ),
            },
            {"role": "user", "content": question},
        ],
        "temperature": 0.4,
        "max_tokens": 1024,
    }
    request = Request(
        GROQ_CHAT_COMPLETIONS_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": "Bearer " + api_key,
            "Content-Type": "application/json",
            "User-Agent": "SiasaAI/1.0",
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=45) as response:
            response_data = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        if exc.code in (400, 404):
            message = (
                "Groq rejected the configured model or request. Check that "
                "GROQ_MODEL is available to this API key."
            )
        elif exc.code == 401:
            message = "Groq rejected the API key. Check GROQ_API_KEY or GROQ_API."
        elif exc.code == 403:
            message = "Groq denied access to this request. Check API-key and network access."
        elif exc.code == 429:
            message = "Groq rate limit reached. Wait a moment and try again."
        else:
            message = "Groq returned HTTP {}. Please try again.".format(exc.code)
        raise GroqClientError(
            message
        ) from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise GroqClientError(
            "Could not connect to Groq. Please try again."
        ) from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise GroqClientError(
            "Groq returned an invalid response. Please try again."
        ) from exc

    try:
        answer = response_data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise GroqClientError(
            "Groq returned an invalid response. Please try again."
        ) from exc

    if not isinstance(answer, str) or not answer.strip():
        raise GroqClientError(
            "Groq returned an empty answer. Please try again."
        )

    return answer.strip()
