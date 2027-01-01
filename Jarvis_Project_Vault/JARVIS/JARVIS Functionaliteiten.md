---
tags: [jarvis, functies]
---

# JARVIS Functionaliteiten

Terug: [[JARVIS]] · Stand van 30-12-2026, aangevuld op 31-12

| Onderdeel | Stand |
|---|---|
| Chat met toolgebruik (max. 4 rondes) | Aanwezig; werkt met nagebootst Ollama |
| Spraakherkenning (model `base`, CPU) | Aanwezig; opname aangepast, nog niet bevestigd met de Beats |
| Handsfree luisteren (desktop) | Aanwezig; staat standaard aan |
| Taalkeuze NL/EN | Aanwezig; desktop start in EN, web in NL |
| Spraakuitvoer met Piper | Aanwezig; niet getest |
| Gespreksgeschiedenis (SQLite) | Werkt, maar zonder aparte gesprekken |
| Langetermijngeheugen in Obsidian | Gedeeltelijk: opslaan en zoeken. Sinds 1-1-2027 (nog niet getest op de pc): ook wijzigen en op verzoek verwijderen, met kopie in `.backups` |
| Projecten en taken | Werkt; geen verwijderen (bewust) |
| Orb en statusweergave | Aanwezig |
| Zijbalk (Dashboard, Chat, Projecten, enz.) | Knoppen doen niets |
| Toestemming vragen | Ontbreekt |
| Logging, tests, `requirements.txt` | Niet gezien |
| Persoonlijkheid als in de films ("meneer"/"sir", droge humor) | Sinds 1-1-2027 op branch `jarvis-persona`; nog niet getest op de pc. Ingesteld in `SYSTEM_PROMPT` (`jarvis.py`) |
