# Vrij geheugen Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** JARVIS beheert zijn geheugenmap zelf, met kopieën van oude versies en zonder de bekende geheugenfouten.

**Architecture:** Twee nieuwe functies in `obsidian.py`, aangeboden als tools. De server weigert verwijderen als het bericht er niet om vraagt. De geheugenfouten worden in de bestaande modules opgelost.

**Tech Stack:** Python 3.12+, FastAPI, SQLite, pytest.

**Spec:** `docs/superpowers/specs/2026-12-31-vrij-geheugen-design.md`

## Global Constraints
- Schrijven alleen binnen `VAULT_PATH`; nooit in mappen die met een punt beginnen.
- Geen bevestigingsstap voor geheugen, projecten of taken.
- Niets definitief wissen.
- Teksten en foutmeldingen in het Nederlands.
- Commit nooit sleutels, `.claude/`, databases of logs.
- Tests gebruiken een tijdelijke map en database (`monkeypatch` van `VAULT_PATH` in `obsidian` én `long_term_memory`, en `project_manager.DB_PATH`).

## Review Focus
- `update_note` met lege inhoud: weigeren, notitie blijft gelijk.
- Twee wijzigingen binnen dezelfde seconde: twee kopieën, geen overschrijving.
- "Verwijder dit niet": de tekstcontrole laat dit door; de kopie is dan het vangnet (bewuste grens).
- Niet-UTF-8 notitie bijwerken: kopie byte-voor-byte.
- Onderwerp aan het einde van een zin ("Ik gebruik Python."): wél een link.

---

### Task 1: Notities bijwerken en verwijderen

**Files:** Modify `obsidian.py`; Create `tests/conftest.py`, `tests/test_obsidian.py`

**Interfaces — Produces:**
- `update_note(name: str, content: str) -> str`
- `delete_note(name: str) -> str` (verplaatst naar `.backups/`)
- `may_delete(message: str) -> bool` (woorden: verwijder, wis, gooi ... weg, delete, remove)

- [ ] **Step 1: Falende tests**

```python
def test_update_keeps_old_version(vault):
    create_note("a", "oud"); update_note("a", "nieuw"); update_note("a", "nieuwer")
    assert read_note("a") == "nieuwer"
    assert sorted(p.read_text("utf-8") for p in (vault / ".backups").rglob("*.md")) == ["nieuw", "oud"]
    assert list_notes() == ["a.md"]

def test_update_rejects(vault):
    create_note("a", "oud")
    with pytest.raises(ValueError): update_note("a", "  ")
    with pytest.raises(ValueError): update_note(".obsidian/x", "y")
    with pytest.raises(ValueError): update_note("../x", "y")
    with pytest.raises(FileNotFoundError): update_note("b", "y")

def test_delete_keeps_copy(vault):
    create_note("a", "oud"); delete_note("a")
    assert list_notes() == []
    assert [p.read_text("utf-8") for p in (vault / ".backups").rglob("*.md")] == ["oud"]

def test_may_delete():
    assert may_delete("Verwijder de notitie a") and may_delete("Gooi die notitie weg")
    assert may_delete("delete note a") and not may_delete("Wat weet je over wissels?")
```

- [ ] **Step 2:** `python -m pytest tests/test_obsidian.py -v` → FAIL (import error).
- [ ] **Step 3:** Implementeer. `get_note_path` weigert delen die met een punt beginnen; `list_notes` slaat ze over. Kopie: `.backups/<pad>.<tijdstempel met microseconden>.md`.
- [ ] **Step 4:** Zelfde commando → PASS.
- [ ] **Step 5:** Commit "Notities bijwerken en verwijderen met kopie".

### Task 2: Tools en instructie

**Files:** Modify `tools.py`, `jarvis.py` (`TOOLS`, `SYSTEM_PROMPT`, `chat()`); Test `tests/test_tools.py`

**Interfaces — Consumes:** de functies uit Task 1. **Produces:** tools `update_note(name, content)`, `delete_note(name)`.

- [ ] **Step 1:** Falende test: `execute_tool("update_note", {"name": "a", "content": "nieuw"})` wijzigt de notitie; `execute_tool("delete_note", {"name": "a"})` verwijdert haar.
- [ ] **Step 2:** `python -m pytest tests/test_tools.py -v` → FAIL "Onbekende tool".
- [ ] **Step 3:** Koppel de tools. In `chat()`: `delete_note` geeft een foutresultaat als `may_delete(request.message)` onwaar is. In `SYSTEM_PROMPT` de regel "Overschrijf of verwijder nooit bestaande notities" vervangen door:
  - Onthoud en werk notities uit jezelf bij, zonder te vragen.
  - Lees een notitie voordat je haar bijwerkt en behoud wat nog klopt.
  - Voer een directe opdracht meteen uit.
  - Verwijder alleen als de gebruiker erom vraagt.
- [ ] **Step 4:** `python -m pytest tests -v` → PASS; `python -m py_compile jarvis.py` geeft geen uitvoer.
- [ ] **Step 5:** Commit "JARVIS mag zijn geheugen zelf beheren".

### Task 3: Geheugenfouten

**Files:** Modify `long_term_memory.py`, `project_manager.py`; Test `tests/test_memory.py`

**Interfaces:** bestaande signatures blijven gelijk.

- [ ] **Step 1: Falende tests**

```python
@pytest.mark.parametrize("text", ["https://docs.python.org", "python main.py",
                                  "`import fastapi`", "```\nollama ps\n```", "C:\\Python\\x.py"])
def test_no_links_in_code(text):
    assert make_wikilinks(text) == text

def test_link_at_sentence_end():
    assert make_wikilinks("Ik gebruik Python.") == "Ik gebruik [[Python]]."

def test_shorter_fact_is_not_a_duplicate(vault):
    save_memory("techniek", "a", "Ik gebruik Python 3.13")
    assert "al in" not in save_memory("techniek", "b", "Ik gebruik Python 3")
    assert "al in" in save_memory("techniek", "c", "ik gebruik  python 3")

def test_search_whole_words(vault):
    save_memory("techniek", "Post", "Mijn email staat open")
    assert search_memory("ai") == []

def test_project_name_ignores_case(db):
    assert create_project("JARVIS")["success"]
    assert not create_project("jarvis")["success"]
```

- [ ] **Step 2:** `python -m pytest tests/test_memory.py -v` → FAIL.
- [ ] **Step 3:** `make_wikilinks` slaat codeblokken, inline code, URL's, paden, bestaande links en commando's (onderwerp gevolgd door bestandsnaam, optie of `ps`/`pull`/`run`) over. Dubbelcontrole vergelijkt de hele genormaliseerde inhoud per vermelding, ook in `create_knowledge_note`. `calculate_relevance` matcht op woordgrenzen. `create_project` controleert de naam hoofdletterongevoelig.
- [ ] **Step 4:** `python -m pytest tests -v` → PASS.
- [ ] **Step 5:** Commit "Geheugenfouten opgelost".
