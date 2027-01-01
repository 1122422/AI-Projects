"""Spreektekst opschonen en een licht effect op de stem."""

import re

import numpy as np


def clean_for_speech(text: str) -> str:
    """Haal weg wat niet voorgelezen moet worden."""
    text = re.sub(r"```.*?```", " The code is on your screen. ", text, flags=re.DOTALL)
    text = re.sub(r"\[([^\]]+)\]\(https?://[^)]+\)", r"\1", text)
    text = re.sub(r"https?://\S+", "the link on your screen", text)
    text = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]+)\]\]", r"\1", text)
    text = re.sub(r"J\.A\.R\.V\.I\.S\.?", "Jarvis", text)
    text = re.sub(r"[*#`|_~>]+", " ", text)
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
