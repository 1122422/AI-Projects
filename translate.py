"""Korte Nederlandse titels naar het Engels vertalen met het lokale model."""

import httpx

OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
MODEL = "gpt-oss:20b"

_cache = {}


def to_english(title: str) -> str | None:
    """Geef de titel in het Engels, of None als vertalen niet lukt."""
    if title in _cache:
        return _cache[title]

    try:
        response = httpx.post(
            OLLAMA_URL,
            json={
                "model": MODEL,
                "messages": [
                    {"role": "system", "content": (
                        "Translate the task title into English. Keep names of "
                        "products and files. If it is already English, repeat it. "
                        "Reply with the title only."
                    )},
                    {"role": "user", "content": title},
                ],
                "stream": False,
                "think": "low",
                "keep_alive": "30m",
            },
            timeout=60,
        )
        response.raise_for_status()
        result = response.json()["message"]["content"].strip().strip('"').rstrip(".")
    except (httpx.HTTPError, KeyError, ValueError):
        return None

    # Een heel verhaal is geen vertaling.
    if not result or "\n" in result or len(result) > 2 * len(title) + 40:
        return None

    _cache[title] = result
    return result
