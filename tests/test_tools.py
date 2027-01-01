import pytest

from obsidian import create_note, read_note, list_notes
from tools import execute_tool


def test_update_and_delete_tools(vault):
    create_note("a", "oud")
    execute_tool("update_note", {"name": "a", "content": "nieuw"})
    assert read_note("a") == "nieuw"
    execute_tool("delete_note", {"name": "a"}, "Verwijder notitie a")
    assert list_notes() == []


def test_delete_needs_request(vault):
    create_note("a", "oud")
    for message in ["", "Wat staat er in a?"]:
        with pytest.raises(PermissionError):
            execute_tool("delete_note", {"name": "a"}, message)
    assert list_notes() == ["a.md"]


def test_update_missing_note_points_to_save_memory(vault):
    with pytest.raises(FileNotFoundError, match="save_memory"):
        execute_tool("update_note", {"name": "Python Version", "content": "3.13"})
