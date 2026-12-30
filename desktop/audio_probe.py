
import json
import urllib.request
import wave
import io

from PySide6.QtWidgets import QApplication
from PySide6.QtMultimedia import (
    QMediaDevices,
    QAudioFormat,
)

API = "http://127.0.0.1:8000"

# Piper een korte testzin laten uitspreken
request = urllib.request.Request(
    API + "/tts",
    data=json.dumps({
        "text": "Goedemorgen. Mijn systemen zijn operationeel."
    }).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST",
)

with urllib.request.urlopen(request, timeout=60) as response:
    audio_data = response.read()

# WAV-informatie uitlezen
with wave.open(io.BytesIO(audio_data), "rb") as wav:
    sample_rate = wav.getframerate()
    channels = wav.getnchannels()
    sample_width = wav.getsampwidth()
    frames = wav.getnframes()

print("\n=== PIPER AUDIO ===")
print("Sample rate:", sample_rate)
print("Kanalen:", channels)
print("Sample width:", sample_width, "bytes")
print("Frames:", frames)
print("Duur:", round(frames / sample_rate, 2), "seconden")

# Uitvoerapparaten controleren
app = QApplication([])

print("\n=== AUDIO-UITVOER ===")

for device in QMediaDevices.audioOutputs():
    fmt = QAudioFormat()
    fmt.setSampleRate(sample_rate)
    fmt.setChannelCount(channels)

    formats = {
        1: QAudioFormat.SampleFormat.UInt8,
        2: QAudioFormat.SampleFormat.Int16,
        4: QAudioFormat.SampleFormat.Int32,
    }

    if sample_width not in formats:
        print(device.description(), "- onbekend WAV-formaat")
        continue

    fmt.setSampleFormat(formats[sample_width])

    print(
        device.description(),
        "- formaat ondersteund:",
        device.isFormatSupported(fmt),
    )

print("\nStandaard uitvoer:")
print(QMediaDevices.defaultAudioOutput().description())
