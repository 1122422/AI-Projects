---
title: JARVIS
tags: [jarvis, index]
bron: "JARVIS – Fase 1: analyse en verbeterplan (PDF, 30-12-2026)"
bijgewerkt: 2026-12-31
---

# JARVIS

Spraakassistent: desktop (PySide6) en webinterface, FastAPI-backend `jarvis.py`, Ollama `gpt-oss:20b`, Faster-Whisper, Piper, geheugen in Obsidian.

**Lees eerst deze pagina; open daarna alleen de notitie die je nodig hebt.**

| Zoek je | Notitie |
|---|---|
| Opbouw en bestanden | [[JARVIS Architectuur]] |
| Code: server, tools, geheugen | [[JARVIS Code Backend]] |
| Code: desktop, web, startscript | [[JARVIS Code Interface]] |
| Wat werkt al | [[JARVIS Functionaliteiten]] |
| Bugs (microfoon, backend, geheugen, desktop, web) | [[JARVIS Fouten]] |
| Veiligheid en risico's | [[JARVIS Risico's]] |
| Prioriteiten en volgende stappen | [[JARVIS Verbeterplan]] |

## Stand van zaken
- Basis is goed: backend, desktop, tools en geheugen zijn logisch gescheiden.
- Grootste problemen: microfoonopname, schrijven zonder toestemming, geheugen dat informatie verminkt of weglaat.
- 31-12: de aangeleverde `desktop/main.py` bevat de microfoonfix en luistert nu handsfree. Nog niet bevestigd met de Beats.

## Later aangepast (bevestigd door Jamie, 31-12)
- Desktop start in het Engels; voor Nederlands klik je op **NL**.
- Microfoon staat meteen aan (handsfree). JARVIS kan zonder toestemming notities en taken aanmaken, zie [[JARVIS Risico's]].
- JARVIS gebruikt `C:\Users\Jamie\JARVIS-Memory` en leest deze projectvault niet.
- Opgelost: `piper_tts` komt uit het pakket `piper-tts==1.9.3`; er is geen eigen bestand nodig.

## Gedrag als in de films (01-01-2027)
- Aanspreekvorm "meneer" / "sir", nooit de voornaam. Stijl: kalme Britse butler met droge humor.
- Aangepast: `jarvis.py` (`SYSTEM_PROMPT` en huidige tijd), `desktop/main.py`, `templates/index.html`, `static/script.js`.
- [ ] Aangepaste bestanden in `C:\Users\Jamie\AI-Projects` zetten
- [ ] Testen met Ollama en de Piper-stem

## Hoe er getest is
- Kopie op Linux (Python 3.12, FastAPI 0.170.8), tijdelijke vault, nagebootst Ollama en microfoonstream.
- Niet getest: Beats, echte spraakherkenning, Ollama, Piper-stem, webinterface.
- Niet ontvangen bij de eerste analyse: `static/script.js`, `static/style.css`, `templates/index.html`, `start_jarvis.bat`, `.claude`-instellingen, backups. De eerste vier zijn later wel bekeken.
