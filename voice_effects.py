"""Spreektekst opschonen en een licht effect op de stem."""

import re

import numpy as np


FILE_TYPES = r"(?:py|js|json|md|txt|bat|exe|db|toml|ya?ml|html|css|onnx|wav|pdf|docx)"

MONTHS = (
    "January February March April May June July August September "
    "October November December"
).split()

# Volgorde telt: eerst de langere vormen.
REPLACEMENTS = [
    (r"\be\.g\.", "for example"),
    (r"\bi\.e\.", "that is"),
    (r"\betc\.(?=\s+[A-Z]|\s*$)", "and so on."),
    (r"\betc\.", "and so on"),
    (r"\bvs\b\.?", "versus"),
    (r"\bapprox\.", "approximately"),
    (r"°\s*C\b", " degrees Celsius"),
    (r"°", " degrees"),
    (r"(?<=\d)[ -]?km(?:/h|[ -](?:per[ -])?h(?:ou)?r)\b", " kilometres per hour"),
    (r"\bkm/h\b", "kilometres per hour"),
    (r"(?<=\d)\s*TB\b", " terabytes"),
    (r"(?<=\d)\s*GB\b", " gigabytes"),
    (r"(?<=\d)\s*MB\b", " megabytes"),
    (r"(?<=\d)\s*GHz\b", " gigahertz"),
    (r"(?<=\d)\s*ms\b", " milliseconds"),
    (r"€\s?(\d+)[.,](\d\d)\b", r"\1 euros \2"),
    (r"€\s?(\d+)", r"\1 euros"),
    (r"\bgpt-oss(?::|-)?(\d+)b\b", r"GPT O S S \1 B"),
    (r"\bte_doen\b", "to do"),
    (r"\s*(?:->|=>|→)\s*", " to "),
    (r"\s+=\s+", " equals "),
    (r"\s+\+\s+", " plus "),
    (r"~\s?(?=\d)", "about "),
    (r"#(?=\d)", "number "),
    (r"\s*&\s*", " and "),
    (r"\band/or\b", "and or"),
]


def spoken_date(match: re.Match) -> str:
    year, month, day = (int(part) for part in match.groups())

    if not (1 <= month <= 12 and 1 <= day <= 31):
        return match.group()

    return f"{day} {MONTHS[month - 1]} {year}"


def spoken_time(match: re.Match) -> str:
    hour, minute = int(match.group(1)), int(match.group(2))

    if minute == 0:
        return f"{hour} o'clock" if 1 <= hour <= 12 else f"{hour} hundred"

    return f"{hour} oh {minute}" if minute < 10 else f"{hour} {minute}"


def clean_for_speech(text: str) -> str:
    """Maak van geschreven tekst iets wat je hardop zou zeggen."""
    # Het model gebruikt soms bijzondere streepjes en spaties.
    text = re.sub(r"[\u2010\u2011]", "-", text)
    text = re.sub(r"[\u00a0\u202f]", " ", text)
    text = re.sub(r"```.*?```", " The code is on your screen. ", text, flags=re.DOTALL)
    text = re.sub(r"\[([^\]]+)\]\(https?://[^)]+\)", r"\1", text)
    text = re.sub(r"(?:https?://|www\.)\S+?(?=[.,;:!?]?(?:\s|$))", "the link on your screen", text)
    text = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]+)\]\]", r"\1", text)
    text = re.sub(r"J\.A\.R\.V\.I\.S\.?", "Jarvis", text)

    # Paden: alleen de laatste naam. Bestandsnamen: zonder ".py" en dergelijke.
    text = re.sub(r"(?:\b[A-Za-z]:\\|(?<!\w)/)?(?:[\w.-]+[\\/])+([\w-]+\." + FILE_TYPES + r")\b", r"\1", text)
    text = re.sub(r"\b[A-Za-z]:\\(?:[\w.-]+\\)*([\w.-]*[\w-])", r"\1", text)
    text = re.sub(r"\b(Node|Next|Vue|Three)\.js\b", r"\1 JS", text)
    text = re.sub(r"\b([\w-]+)\." + FILE_TYPES + r"\b", r"\1", text)
    text = re.sub(r"(?<!\w)\.(?=" + FILE_TYPES + r"\b)", "", text)

    text = re.sub(r"\b(\d{4})-(\d\d)-(\d\d)\b", spoken_date, text)
    text = re.sub(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", spoken_time, text)

    for pattern, replacement in REPLACEMENTS:
        text = re.sub(pattern, replacement, text)

    # Schuine strepen: "24/7" blijft twee getallen, "on/off" wordt "on or off".
    text = re.sub(r"(?<=\d)/(?=\d)", " ", text)
    text = re.sub(r"(?<=[A-Za-z])/(?=[A-Za-z])", " or ", text)

    text = re.sub(r"(?<=\w):(?=\w)", " ", text)
    text = re.sub(r"[*#`|_~<>=\\/]+", " ", text)
    text = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]", "", text)

    return re.sub(r" +([.,;:!?])", r"\1", " ".join(text.split()))


def jarvis_effect(samples: np.ndarray, rate: int) -> np.ndarray:
    """Bewerk 16-bits mono audio: helderder, gelijkmatiger, vleugje echo."""
    if samples.size == 0:
        return samples

    delay = int(rate * 0.018)
    audio = np.concatenate([samples.astype(np.float64) / 32768, np.zeros(delay)])

    # Toon: rommel onder 80 Hz weg, iets meer helderheid rond 3 kHz.
    spectrum = np.fft.rfft(audio)
    freq = np.fft.rfftfreq(audio.size, 1 / rate)
    gain = np.clip(freq / 80, 0, 1) * (1 + 0.4 * np.exp(-(((freq - 3000) / 1500) ** 2)))
    audio = np.fft.irfft(spectrum * gain, audio.size)

    # Zachte compressie: harde stukken iets terug.
    window = max(1, int(rate * 0.01))
    level = np.sqrt(np.convolve(audio ** 2, np.ones(window) / window, mode="same") + 1e-12)
    audio *= np.minimum(1.0, (0.2 / level) ** 0.3)

    # Korte, zachte echo.
    echo = audio.copy()
    echo[delay:] += 0.12 * audio[:-delay]

    # Zelfde piek als het origineel, dus nooit oversturen.
    peak = np.max(np.abs(echo))
    if peak > 0:
        echo *= np.max(np.abs(samples.astype(np.float64))) / peak

    return np.clip(echo, -32768, 32767).astype(np.int16)
