"""Test welke microfoon geluid levert. Slaat geen audio op."""
import threading
import time

import sounddevice as sd


def test(index, in_thread=False):
    result = {"blocks": 0, "peak": 0, "error": ""}

    def callback(indata, frames, time_info, status):
        result["blocks"] += 1
        result["peak"] = max(result["peak"], int(abs(indata.astype("int32")).max()))

    def record():
        try:
            rate = int(sd.query_devices(index)["default_samplerate"])
            with sd.InputStream(device=index, samplerate=rate, channels=1,
                                dtype="int16", blocksize=rate // 20,
                                callback=callback):
                time.sleep(4)
        except Exception as error:
            result["error"] = str(error)

    if in_thread:
        thread = threading.Thread(target=record)
        thread.start()
        thread.join()
    else:
        record()

    return result


default = sd.default.device[0]
print("Standaardmicrofoon: index", default)
print("Praat tijdens de hele test.\n")

for index, device in enumerate(sd.query_devices()):
    if device["max_input_channels"] < 1:
        continue
    api = sd.query_hostapis(device["hostapi"])["name"]
    print(f"[{index}] {device['name']} ({api}): {test(index)}", flush=True)

print("\nStandaardmicrofoon in een aparte thread:", test(default, in_thread=True))
