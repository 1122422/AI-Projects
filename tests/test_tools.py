import pytest

from obsidian import create_note, read_note, list_notes
from tools import execute_tool, allowed_tools, route_tool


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


@pytest.mark.parametrize("name", [
    "JARVIS-Geheugen/Kennis/Python.md", "jarvis-geheugen/Technische-Kennis",
    "Technische-Kennis.md",
])
def test_memory_files_only_change_through_save_memory(vault, name):
    execute_tool("save_memory", {
        "category": "techniek", "title": "Python version",
        "content": "Python 3.15",
    })
    files = sorted(vault.rglob("*.md"))
    before = [p.read_bytes() for p in files]

    with pytest.raises((PermissionError, FileNotFoundError)) as error:
        execute_tool("update_note", {"name": name, "content": "Python 3.13"})

    assert "save_memory" in str(error.value)
    assert "Python version" in str(error.value)
    assert [p.read_bytes() for p in files] == before


def test_note_tools_only_offered_when_note_is_mentioned():
    names = ["create_note", "update_note", "save_memory"]
    tools = [{"function": {"name": name}} for name in names]
    offered = lambda message: [t["function"]["name"] for t in allowed_tools(tools, message)]

    assert offered("Ik gebruik nu Python 3.13") == ["save_memory"]
    assert offered("Maak een notitie test") == names
    assert offered("update that note") == names


@pytest.mark.parametrize("tool", ["create_note", "update_note"])
def test_fact_written_as_note_goes_to_memory(vault, tool):
    execute_tool("save_memory", {
        "category": "techniek", "title": "Python versie", "content": "Python 3.13",
    })
    name, arguments = route_tool(
        tool, {"name": "PythonVersion.md", "content": "Python 3.15"},
        "ik wil dat je de versie verandert naar 3.15",
    )
    execute_tool(name, arguments)
    text = (vault / "JARVIS-Geheugen/Technische-Kennis.md").read_text("utf-8")

    assert name == "save_memory"
    assert "3.15" in text and "3.13" not in text
    assert not (vault / "PythonVersion.md").exists()


def test_note_request_and_memory_files_are_not_rerouted():
    arguments = {"name": "test", "content": "hallo"}
    assert route_tool("create_note", arguments, "Maak een notitie test")[0] == "create_note"

    memory = {"name": "Technische-Kennis.md", "content": "x"}
    assert route_tool("update_note", memory, "Pas dat aan")[0] == "update_note"
