---
tags: [jarvis, bugs]
---

# JARVIS Fouten

Terug: [[JARVIS]] · Gevonden op 30-12-2026

## Controle met de code van 31-12 (gelezen, niet uitgevoerd)
- **Desktop start in het Engels** (`current_language = "en"`): Nederlandse spraak wordt dan als Engels herkend. Kies NL of pas de standaard aan.
- Desktop luistert standaard meteen handsfree: alles wat als spraak wordt herkend gaat naar JARVIS. Zie [[JARVIS Risico's]].
- Microfoonpunten hieronder zijn van 30-12 en grotendeels opgelost in de huidige `main.py`. Apparaatkeuze ontbreekt nog.
- Backend, geheugen en webfouten hieronder zitten nog in de code.
- Desktop herverbindt nu bij starten, maar merkt niet als de backend later uitvalt.
- Te controleren: code importeert `piper_tts`, terwijl het pakket `piper-tts` normaal als `piper` wordt geïmporteerd. Is er een eigen `piper_tts.py`?

## Microfoon
- Waarschijnlijke oorzaak van "Geen audio opgenomen": stoppen voordat de stream het eerste audioblok levert. Nagebootst met een trage stream. Bluetooth opent vaak traag en de interface zegt al "JARVIS LUISTERT" voordat de stream open is. Of dit bij de Beats speelt, moet op de pc blijken.
- Levert het apparaat niets (bv. losgekoppeld), dan merk je dat pas na het stoppen.
- Geen apparaatkeuze; alleen de Windows-standaard.
- Opnemen stopt lopende spraak niet, dus JARVIS kan zichzelf opnemen. Het einde van die audio zet de status op stand-by terwijl je nog opneemt.
- Tijdens opnemen/herkennen kun je typen en verzenden; herkende tekst kan blijven hangen en getypte tekst overschrijven.

### Microfoonfix (in nieuwe kopie van `main.py`)
Status "microfoon openen" tot eerste audioblok, melding na 3 s zonder audio, opname op standaardfrequentie van het apparaat, spraak stopt bij opnemen, invoer geblokkeerd tijdens opnemen en herkennen, opnieuw verbinden met backend, logbestand `jarvis_desktop.log`. Getest met nagebootste microfoon, **nog niet met de Beats**.

## Backend en AI
- Starten vanuit andere map mislukt (`Directory 'static' does not exist`); paden en `jarvis_memory.db` hangen af van de huidige map.
- Desktop plakt "Antwoord in het Nederlands." voor elk bericht; dat wordt zo in de geschiedenis bewaard.
- Mislukte aanvraag laat bericht zonder antwoord in de geschiedenis achter.
- Leeg modelantwoord wordt als geslaagd opgeslagen; de stemaanvraag faalt daarna.
- Time-out meldt "Ollama niet bereikbaar:" zonder uitleg.
- Ontbrekende notitie geeft 500 i.p.v. 404. Pad buiten de vault wordt geblokkeerd, maar ook als 500.
- Tools draaien direct in de async-route en houden de server vast.

## Geheugen en projecten
- Links verminken tekst: `https://docs.python.org` wordt `https://docs.[[Python]].org`, `python main.py` wordt `[[Python]] main.py`.
- Informatie gaat verloren: na "Ik gebruik Python 3.13" wordt "Ik gebruik Python 3" als dubbel geweigerd (vergelijkt alleen stuk tekst).
- Zoeken op "ai" vindt ook "email".
- `JARVIS` en `jarvis` kunnen als twee projecten bestaan.

## Desktop
- Hoofdvenster sluiten beëindigt de hele app; de zwevende orb kan het niet heropenen.
- Indeling vraagt minimaal ongeveer 1074×665, terwijl 900×600 is toegestaan.
- Backend wordt alleen bij opstarten gecontroleerd; later starten blijft "OFFLINE" (opnieuw verbinden zit in de fix-kopie).
- Uit de code: tijdelijk WAV-bestand wordt bij afsluiten waarschijnlijk niet verwijderd.

## Webinterface en startscript
Berichten en projecten worden als platte tekst getoond (beschermt tegen HTML-injectie).
- Webmicrofoon gebruikt niet Faster-Whisper maar de browserherkenning; in Chrome gaat audio standaard naar Google (niet lokaal).
- Zin met "dempen", "stilte" of "mute" zet de webmicrofoon uit i.p.v. te verzenden.
- Nieuw antwoord wordt niet uitgesproken zolang het vorige speelt; "STEM UIT" stopt lopende audio niet.
- Statusstip blijft groen als backend offline is; verbinding en projecten alleen bij laden opgehaald.
- Startscript wacht vast 4 s; bij trager laden bleef de desktop op "OFFLINE".
- Backend blijft draaien na sluiten desktop. Sluit dat venster na backendwijzigingen, anders draait oude code.
