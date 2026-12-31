---
tags: [jarvis, architectuur]
---

# JARVIS Architectuur

Terug: [[JARVIS]]

```mermaid
graph TD
    D["desktop/main.py + reactor.py"] -->|HTTP :8000| J[jarvis.py]
    W[webinterface] --> J
    J --> O["Ollama gpt-oss:20b"]
    J --> S["Faster-Whisper en Piper"]
    J --> M["memory.py: gesprekken"]
    J --> T[tools.py]
    T --> OB[obsidian.py]
    T --> L[long_term_memory.py]
    T --> P[project_manager.py]
```

## Bijzonderheden
- Projectmap: `C:\Users\Jamie\AI-Projects` (Git-repo); deze vault staat erin als `Jarvis_Project_Vault`.
- Import `piper_tts` is in orde: die module zit in het pakket `piper-tts==1.9.3`.
- GitHub: `1122422/AI-Projects`, branch `main`.
- `tts.py` wordt niet door de backend gebruikt; `jarvis.py` heeft eigen Piper-code.
- `audio_devices.py`, `audio_probe.py` en `mic_test.py` zijn losse testscripts.
- Details per bestand: [[JARVIS Code Backend]] en [[JARVIS Code Interface]].
- JARVIS gebruikt de vault `C:\Users\Jamie\JARVIS-Memory`, niet deze projectvault.
- Gespreksgeschiedenis staat in SQLite (`jarvis_memory.db`).
- Webinterface: `templates/index.html`, `static/script.js`, `static/style.css`.
- Startscript: `start_jarvis.bat`.
