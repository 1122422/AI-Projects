import pytest

from obsidian import (
    create_note, read_note, list_notes,
    update_note, delete_note, may_delete,
)


def copies(vault):
    return sorted(p.read_bytes() for p in (vault / ".backups").rglob("*.md"))


def test_update_keeps_old_version(vault):
    create_note("a", "oud")
    update_note("a", "nieuw")
    update_note("a", "nieuwer")
    assert read_note("a") == "nieuwer"
    assert copies(vault) == [b"nieuw", b"oud"]
    assert list_notes() == ["a.md"]


def test_update_rejects(vault):
    create_note("a", "oud")
    for name, content in [("a", "  "), (".obsidian/x", "y"), ("../x", "y")]:
        with pytest.raises(ValueError):
            update_note(name, content)
    with pytest.raises(FileNotFoundError):
        update_note("b", "y")
    assert read_note("a") == "oud"


def test_update_copies_bytes(vault):
    (vault / "a.md").write_bytes(b"\xff\xfe oud\r\n")
    update_note("a", "nieuw")
    assert copies(vault) == [b"\xff\xfe oud\r\n"]


def test_delete_keeps_copy(vault):
    create_note("a", "oud")
    delete_note("a")
    assert list_notes() == []
    assert copies(vault) == [b"oud"]
    with pytest.raises(FileNotFoundError):
        delete_note("a")


def test_may_delete():
    assert may_delete("Verwijder de notitie a")
    assert may_delete("Gooi die notitie weg")
    assert may_delete("Antwoord in het Nederlands. Wis notitie a")
    assert may_delete("delete note a")
    assert not may_delete("Wat weet je over wissels?")
