# Ontwerp: vrij geheugen voor JARVIS

Goedgekeurd door Jamie op 31-12-2026.

## Bedoeling
JARVIS beheert zijn eigen geheugen zonder te vragen. Vragen is alleen nodig voor belangrijke
dingen buiten dat geheugen (bestanden maken of wijzigen, de pc bedienen) die JARVIS zelf bedenkt.
Een directe opdracht van Jamie wordt meteen uitgevoerd, zonder tweede bevestiging.

## Nu
- Binnen `C:\Users\Jamie\JARVIS-Memory` zelf notities maken en bijwerken, zonder bevestiging.
- Van elke gewijzigde notitie blijft de oude versie bewaard (`.backups/`).
- Verwijderen alleen als Jamie erom vraagt; ook dan blijft een kopie bewaard.
- Projecten en taken blijven zonder bevestiging.
- Geheugenfouten oplossen: links in URL's, code en commando's; dubbelcontrole per vermelding;
  zoeken op hele woorden; `JARVIS` en `jarvis` als één project.

## Later (niet in dit werk)
Bevestigingsknop, samen met de eerste functie voor bestanden of pc-bediening.
Dan ook beslissen hoe spraak van anderen niet als opdracht telt (bv. eerst "JARVIS" zeggen).

## Niet de bedoeling
Schrijven buiten de geheugenmap, `.obsidian` of `.backups` aanpassen, of iets definitief wissen.

## Aanpakken
1. **Vrij binnen de geheugenmap, knop later** (gekozen): er is nu niets buiten het geheugen om te bewaken.
2. Knop voor elke schrijfactie: veiliger, maar Jamie wil geen dubbele bevestiging.
3. Server wacht midden in het antwoord op een klik: gevoelig voor time-outs.

## Aan de bouwer
Namen van functies en de opzet van de tests.
