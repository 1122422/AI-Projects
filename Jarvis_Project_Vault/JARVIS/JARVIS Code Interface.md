---
tags: [jarvis, code, interface]
bijgewerkt: 2026-12-31
---

# JARVIS Code Interface

Terug: [[JARVIS]] · Zie ook [[JARVIS Code Backend]]

## desktop/main.py (PySide6)
- `STYLE`: opmaak · `API` = http://127.0.0.1:8000
- `MicrophoneRecorder`: luistert handsfree; wacht op spraak, stopt na 1,2 s stilte (max. 30 s), 0,6 s pre-roll; `AUDIO_TIMEOUT` 3 s, `OPEN_TIMEOUT` 10 s
- `FloatingOrb`: zwevende, versleepbare orb; klik opent het venster
- `JarvisWindow`:
  - `ensure_listening` (elke 300 ms), `stop_listening`, `toggle_mic`
  - `handle_recording` → `/stt` → `handle_transcription` → `send_message`
  - `handle_chat` → `request_speech` → `handle_speech` (1,2 s zachte ruis vooraf voor Bluetooth)
  - `check_backend` (opnieuw na 3 s zolang offline), `poll_backend_status` (elke 400 ms tijdens wachten op antwoord)
  - `set_language`: standaard **`en`**; microfoon staat standaard **aan**
- Logbestand: `jarvis_desktop.log`

## desktop/reactor.py
`ReactorWidget`: geanimeerde orb met 7 statussen. Los starten: testvenster, toetsen 1-7.

## Web
- `templates/index.html`: chat, taalknoppen, microfoon, stem, projecten, systeemstatus
- `static/script.js`: `sendMessage`, `speakText`, browser-spraakherkenning (`startRecognition`), spraakcommando's (`handleVoiceCommand`), `loadProjects`, `checkConnection`; standaardtaal `nl-NL`
- `static/style.css`: donker thema, kleuren in `:root`

## Start en testscripts
- `start_jarvis.bat`: controleert `/health`, start zo nodig uvicorn, wacht 4 s, start de desktop
- `mic_test.py`: test elke microfoon 4 s, slaat niets op
- `audio_devices.py`: toont in- en uitvoerapparaten
- `audio_probe.py`: test Piper-audio en uitvoerformaat (backend moet draaien)
