import pytest

from long_term_memory import (
    make_wikilinks, save_memory, search_memory, create_knowledge_note,
)
from project_manager import create_project


@pytest.mark.parametrize("text", [
    "https://docs.python.org", "python main.py", "`import fastapi`",
    "```\nimport sqlite\n```", "C:\\Python\\x.py", "ollama ps",
    "ollama pull gpt-oss:20b", "[docs](https://x.nl/FastAPI)", "[[Python]]",
])
def test_no_links_in_code(text):
    assert make_wikilinks(text) == text


def test_link_in_normal_text():
    assert make_wikilinks("Ik gebruik Python.") == "Ik gebruik [[Python]]."
    assert make_wikilinks("Ollama draait gpt-oss:20b") == "[[Ollama]] draait [[gpt-oss-20b]]"


def test_shorter_fact_is_not_a_duplicate(vault):
    save_memory("techniek", "a", "Ik gebruik Python 3.13")
    assert "al in" not in save_memory("techniek", "b", "Ik gebruik Python 3")
    assert "al in" in save_memory("techniek", "c", "ik gebruik  python 3")
    note = (vault / "JARVIS-Geheugen/Kennis/Python.md").read_text("utf-8")
    assert "Ik gebruik [[Python]] 3\n" in note


def test_multiline_duplicate(vault):
    text = "Regel een.\n\n## Kop\n\nRegel twee."
    save_memory("techniek", "a", text)
    assert "al in" in save_memory("techniek", "b", text)


def test_search_whole_words(vault):
    save_memory("techniek", "Post", "Mijn email staat open")
    assert search_memory("ai") == []
    assert search_memory("email")


def test_project_name_ignores_case(db):
    assert create_project("JARVIS")["success"]
    assert not create_project("jarvis")["success"]


def test_memory_keeps_old_versions(vault):
    save_memory("techniek", "a", "Ik gebruik Python")
    main = vault / "JARVIS-Geheugen/Technische-Kennis.md"
    note = vault / "JARVIS-Geheugen/Kennis/Python.md"
    old = [main.read_bytes(), note.read_bytes()]

    save_memory("techniek", "b", "Python is snel")
    copies = [p.read_bytes() for p in (vault / ".backups").rglob("*.md")]

    assert sorted(copies) == sorted(old)


@pytest.mark.parametrize("text", [
    "pip install fastapi",
    "Code:\n\n    import fastapi",
    "~~~\nimport sqlite\n~~~",
])
def test_no_links_in_commands(vault, text):
    assert make_wikilinks(text) == text
    save_memory("techniek", "c", text)
    assert not (vault / "JARVIS-Geheugen/Kennis").exists()


def test_indented_list_item_gets_link():
    assert make_wikilinks("    - Python") == "    - [[Python]]"


@pytest.mark.parametrize("category", ["programming", "development", "iets anders"])
def test_unknown_category_is_still_saved(vault, category):
    save_memory(category, "Python", "Ik gebruik Python 3.13")
    note = vault / "JARVIS-Geheugen/Technische-Kennis.md"
    assert "3.13" in note.read_text("utf-8")


def test_same_subject_replaces_old_entry(vault):
    save_memory("techniek", "User's Python version", "3.13")
    result = save_memory("techniek", "Python version", "Using Python 3.14")
    text = (vault / "JARVIS-Geheugen/Technische-Kennis.md").read_text("utf-8")
    assert "3.14" in text and "3.13" not in text
    assert "3.13" in result  # het model krijgt de oude inhoud terug
    assert any("3.13" in p.read_text("utf-8")
               for p in (vault / ".backups").rglob("*.md"))


def test_replace_cleans_other_category_and_knowledge_note(vault):
    save_memory("voorkeuren", "Python version", "Ik gebruik Python 3.13")
    save_memory("techniek", "Python version", "Ik gebruik Python 3.14")
    everything = "".join(p.read_text("utf-8")
                         for p in (vault / "JARVIS-Geheugen").rglob("*.md"))
    assert "3.14" in everything and "3.13" not in everything


def test_other_subject_is_kept(vault):
    save_memory("techniek", "Python version", "3.14")
    save_memory("techniek", "Ollama model", "gpt-oss:20b")
    text = (vault / "JARVIS-Geheugen/Technische-Kennis.md").read_text("utf-8")
    assert "3.14" in text and "gpt-oss" in text
