---
tags: [jarvis, code, backend]
bijgewerkt: 2026-12-31
---

# JARVIS Code Backend

Terug: [[JARVIS]] · Zie ook [[JARVIS Code Interface]]

## jarvis.py (FastAPI-server)
- Instellingen: `OLLAMA_URL` (127.0.0.1:11434), `MODEL` gpt-oss:20b, `PIPER_MODEL` voices/jarvis-high.onnx
- `JARVIS_STATUS` + `set_jarvis_status()`: live status (standby, listening, thinking, memory, tools, speaking, error)
- `TOOLS`: 11 tooldefinities voor Ollama · `SYSTEM_PROMPT`: gedrag en korte spreekstijl
- `lifespan()`: database en Piper-stem laden
- `generate_wav()`: spraak maken, haalt opmaaktekens weg
- `load_whisper()` / `transcribe_audio()`: model `base`, CPU, int8, VAD-filter; laadt pas bij eerste gebruik
- `chat()`: bewaart bericht, haalt 10 berichten op, max. 4 toolrondes, timeout 180 s, `think: low`, `keep_alive: 30m`

| Route | Doel |
|---|---|
| `GET /` | webpagina |
| `GET /health`, `GET /status` | verbinding en live status |
| `POST /chat` | gesprek met tools |
| `POST /tts`, `POST /stt` | spraak uit en in |
| `GET /projects`, `GET /tasks` | projecten en taken |
| `GET /notes`, `GET /notes/read` | notities |
| `GET /memory/search` | geheugen zoeken |

**Nieuwe tool toevoegen:** functie maken, koppelen in `tools.py`, definitie in `TOOLS` in `jarvis.py`.

## tools.py
`execute_tool(naam, argumenten)` koppelt: `list_notes`, `read_note`, `create_note`, `save_memory`, `search_memory`, `create_project`, `list_projects`, `update_project_status`, `add_task`, `list_tasks`, `update_task_status`. Onbekende naam geeft `ValueError`.

## memory.py (gespreksgeschiedenis)
SQLite `jarvis_memory.db` (relatief pad), tabel `conversations`. Functies: `initialize_memory`, `save_message`, `get_recent_messages(limit=10)`.

## obsidian.py
- `VAULT_PATH` = `C:\Users\Jamie\JARVIS-Memory`
- `get_note_path` (blokkeert paden buiten de vault), `list_notes`, `read_note`, `create_note` (overschrijft nooit)

## long_term_memory.py
- Bestanden in `JARVIS-Geheugen/`: `Projecten.md`, `Technische-Kennis.md`, `Werkvoorkeuren.md`, map `Kennis/`
- Categorieën: projecten, techniek, voorkeuren (met aliassen)
- `TOPICS` voor automatische wikilinks: Python, Ollama, Obsidian, gpt-oss-20b, FastAPI, SQLite
- `save_memory` → `make_wikilinks` → `create_knowledge_note`
- `search_memory`: scoren met `calculate_relevance`, plus gekoppelde notities, max. 10 resultaten

## project_manager.py
- SQLite `jarvis_projects.db` naast het script; tabellen `projects` en `tasks`
- Projectstatus: actief, gepauzeerd, afgerond · Taakstatus: te_doen, bezig, afgerond
- `create_project`, `list_projects`, `update_project_status`, `add_task` (deadline YYYY-MM-DD), `list_tasks`, `update_task_status`

## tts.py
`generate_speech(text)`: losse Piper-functie, niet gebruikt door de backend.
