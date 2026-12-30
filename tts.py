import io
import wave
from functools import lru_cache
from pathlib import Path

from piper_tts import PiperVoice

MODEL_PATH = Path(__file__).parent / "voices" / "jarvis-high.onnx"


@lru_cache(maxsize=1)
def get_voice():
    if not MODEL_PATH.exists():
        raise FileNotFoundError(f"Stemmodel niet gevonden: {MODEL_PATH}")

    print("JARVIS: Britse stem laden...", flush=True)
    return PiperVoice.load(str(MODEL_PATH))


def generate_speech(text: str) -> bytes:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Er is geen tekst om uit te spreken.")

    voice = get_voice()

    audio_buffer = io.BytesIO()

    with wave.open(audio_buffer, "wb") as wav_file:
        voice.synthesize_wav(text.strip(), wav_file)

    return audio_buffer.getvalue()
