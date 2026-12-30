---
tags: [jarvis, veiligheid]
---

# JARVIS Risico's

Terug: [[JARVIS]]

- **Schrijven zonder toestemming (hoog):** `create_note` werd in de test direct uitgevoerd; ook geheugen, projecten en taken. Tekst in een notitie kan het model tot zulke acties aanzetten.
- **Handsfree microfoon (code van 31-12):** de desktop luistert standaard meteen; gesprekken in de kamer kunnen als opdracht binnenkomen en tot schrijfacties leiden.
- **Geen controle over geheugen:** het model bepaalt wat bewaard wordt; wissen kan alleen handmatig in Obsidian.
- **API zonder authenticatie:** op `127.0.0.1` houden. Lokaal token toevoegen vóór er tools komen die de computer bedienen.
- **Contextlengte (te controleren):** `num_ctx` is niet ingesteld; bij kleine standaard kan Ollama een deel van het gesprek afkappen. Controleer met `ollama ps`.
- **Eerste spraakopdracht:** Whisper laadt dan pas en moet zo nodig eerst downloaden. Desktop heeft geen eigen time-out.
- **Geen versiebeheer gezien:** losse `.backup`-bestanden zijn geen veilig vangnet.
