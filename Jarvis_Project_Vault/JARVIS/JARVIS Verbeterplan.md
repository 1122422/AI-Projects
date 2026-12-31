---
tags: [jarvis, plan, taken]
---

# JARVIS Verbeterplan

Terug: [[JARVIS]] · Details: [[JARVIS Fouten]], [[JARVIS Risico's]]

## Prioriteiten
- [x] **0 Vangnet:** Git met `.gitignore`, `requirements.txt` uit `.venv` (nieuw)
  - [x] `.gitignore` in de projectmap (31-12)
  - [x] `pip freeze > requirements.txt`
  - [x] `git init`, `git add`, `git status` (geen `.venv` of `.db` erbij)
  - [x] `*.wav` en `workspace.json` uitgesloten, commit "Beginstand" (`effb998`, 34 bestanden)
- [x] **GitHub:** private repo maken, pushen en aan Claude koppelen
  - [x] `.claude/` uit Git gehaald vóór de eerste push (commit `4449ba5`)
  - [x] Gepusht naar `1122422/AI-Projects` (branch `main`)
  - [x] Claude toegang gegeven (31-12)
  - [ ] Sleutel in `.claude/settings.json` vernieuwen
- [ ] **1 Spraak (kritiek):** status "microfoon openen" tot eerste blok, melding na 3 s zonder audio, opnemen op standaardfrequentie, spraak stoppen bij opname, invoer blokkeren (`desktop/main.py`). *Microfoonfix werkt (bevestigd door Jamie, 31-12). Haperende stem opgelost: de animatie tekende te vaak (`self.timer.start(33)` in `desktop/reactor.py`, was 16). Snelheid: nu een paar seconden. Open: opstartgeluidje vóór het eerste woord (ruis in `handle_speech`, `desktop/main.py`: probeer `range(-3, 4)`).*
- [ ] **2 Veiligheid:** bevestigingsknop voor elke schrijvende tool (`jarvis.py`, `tools.py`, `main.py`, webscript)
- [ ] **3 Geheugenbugs:** geen links in URL's en code, dubbelcontrole per vermelding, zoeken op hele woorden (`long_term_memory.py`, `project_manager.py`)
- [ ] **4 Stabiliteit:** vaste paden, taal als apart veld, duidelijke fouten, tools in achtergrondthread, logging (`jarvis.py`, `memory.py`, `main.py`)
- [ ] **5 AI-integratie:** `num_ctx` instellen, leeg antwoord afvangen, later streaming (`jarvis.py`)
- [ ] **6 Interface:** orb blijft na sluiten, herverbinden, schaalbare indeling (`main.py`, `reactor.py`)
- [ ] **7 Geheugenbeheer:** bekijken, wijzigen, wissen; aparte gesprekken (geheugenmodules, `main.py`)
- [ ] **8 Nieuwe functies:** apparaatkeuze, werkende zijbalk, bestanden zoeken en lezen met toestemming

## Testen op de pc (microfoonfix)
- [ ] Direct na start stoppen
- [ ] Een zin van 5 seconden
- [ ] Opnemen terwijl JARVIS praat

## Techniek
Ollama, Faster-Whisper, Piper, FastAPI en PySide6 kunnen blijven. Wordt Nederlands slecht herkend: probeer Whisper `small` (trager).
