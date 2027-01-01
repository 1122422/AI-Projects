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
- [ ] **1 Spraak (kritiek):** status "microfoon openen" tot eerste blok, melding na 3 s zonder audio, opnemen op standaardfrequentie, spraak stoppen bij opname, invoer blokkeren (`desktop/main.py`). *Microfoonfix werkt (bevestigd door Jamie, 31-12). Haperende stem opgelost: de animatie tekende te vaak (`self.timer.start` in `desktop/reactor.py`, was 16; bij 33 en 50 kwam hapering terug, daarna op 100 gezet en hapering weg; oorzaak niet helemaal zeker). Snelheid: nu een paar seconden. Open: opstartgeluidje vóór het eerste woord (ruis in `handle_speech`, `desktop/main.py`: probeer `range(-3, 4)`).*
- [ ] **2 Vrij geheugen** (besloten 31-12): JARVIS maakt en wijzigt zelf notities in `JARVIS-Memory`, bewaart oude versies, verwijdert alleen op verzoek. Projecten en taken zonder vragen. Plan: `docs/superpowers/plans/2026-12-31-vrij-geheugen.md`, branch `vrij-geheugen`
  - [x] Gebouwd op de branch (1-1-2027), tests slagen
  - [x] Samengevoegd met `main` (1-1-2027, commit `b1f73a7`)
  - [ ] Testen op de pc met Ollama. *1-1: notitie maken, lezen en verwijderen werkt. Onthouden mislukte door een onbekende categorie; opgelost in `main` (`61f88d6`), opnieuw te testen.*
  - [ ] Later: bevestigingsknop, samen met de eerste functie voor bestanden of pc-bediening; alleen bij acties die JARVIS zelf bedenkt, niet bij een directe opdracht
- [ ] **3 Geheugenbugs:** geen links in URL's en code, dubbelcontrole per vermelding, zoeken op hele woorden (`long_term_memory.py`, `project_manager.py`). *Opgelost en in `main` (1-1-2027); nog niet getest op de pc.*
  - [ ] Keuze maken: de microfoon staat altijd aan, dus een zin van iemand anders kan als opdracht tellen. Bijvoorbeeld: spraak telt alleen met "JARVIS" erin
- [ ] **4 Stabiliteit:** vaste paden, taal als apart veld, duidelijke fouten, tools in achtergrondthread, logging (`jarvis.py`, `memory.py`, `main.py`)
- [ ] **5 AI-integratie:** `num_ctx` instellen, leeg antwoord afvangen, later streaming (`jarvis.py`)
- [ ] **6 Interface:** orb blijft na sluiten, herverbinden, schaalbare indeling (`main.py`, `reactor.py`)
- [ ] **7 Geheugenbeheer:** bekijken, wijzigen, wissen; aparte gesprekken (geheugenmodules, `main.py`)
- [ ] **8 Nieuwe functies:** apparaatkeuze, werkende zijbalk, bestanden zoeken en lezen met toestemming

## Engelse JARVIS (1-1-2027, branch `english-jarvis`)
- [x] Alleen Engels (`ENGLISH_ONLY` in `config.py`), nieuw karakter in `persona.py`
- [x] Stem iets vlotter met licht filmeffect (`voice_effects.py`)
- [x] Begroeting bij het opstarten, briefing en weer (`extras.py`, Open-Meteo, online)
- [x] Gesprekgeschiedenis alleen van de laatste 3 uur
- [ ] Testen op de pc: stem, begroeting, "brief me", weer
- [x] Uitspraak van afkortingen, symbolen en bestandsnamen; Nederlandse titels worden vertaald (`translate.py`)
- [x] Nieuws (per onderwerp van allerlei sites, anders BBC) en thuisplaats uit het geheugen voor het weer
- [ ] Op de pc nagaan of de begroeting nu vanaf het eerste woord te horen is
- [x] Internet zoeken en pagina's lezen (`websearch.py`, DuckDuckGo); na webtekst niets opslaan zonder dat Jamie erom vraagt
- [ ] Zoeken testen op de pc
- [ ] Daarna samenvoegen met `main`
- [ ] Later: per zin voorlezen (sneller eerste geluid), "one moment, sir" bij traag werk, timers

## Testen op de pc (microfoonfix)
- [ ] Direct na start stoppen
- [ ] Een zin van 5 seconden
- [ ] Opnemen terwijl JARVIS praat

## Techniek
Ollama, Faster-Whisper, Piper, FastAPI en PySide6 kunnen blijven. Wordt Nederlands slecht herkend: probeer Whisper `small` (trager).
