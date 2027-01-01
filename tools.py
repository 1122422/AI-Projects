
import re

from obsidian import (
    list_notes,
    read_note,
    create_note,
    update_note,
    delete_note,
    may_delete,
)
from extras import get_briefing, get_news, get_weather
from long_term_memory import (
    save_memory,
    search_memory,
    memory_titles,
    is_memory_file,
)

from project_manager import (
    create_project,
    list_projects,
    update_project_status,
    add_task,
    list_tasks,
    update_task_status,
)


NOTE_TOOLS = ("create_note", "update_note")
MEMORY_FILE_NAMES = ("projecten", "technische-kennis", "werkvoorkeuren")


def mentions_note(message: str) -> bool:
    return bool(re.search(r"\b(\w*notitie\w*|notes?)\b", message, re.IGNORECASE))


def allowed_tools(tools: list, message: str) -> list:
    """Notities schrijven kan alleen als de gebruiker over een notitie praat."""
    if mentions_note(message):
        return tools

    return [
        tool for tool in tools
        if tool["function"]["name"] not in NOTE_TOOLS
    ]


def route_tool(tool_name: str, arguments: dict, message: str):
    """Maakt het model van een feit toch een notitie, bewaar het dan als feit."""
    if tool_name not in NOTE_TOOLS or mentions_note(message):
        return tool_name, arguments

    name = str(arguments.get("name", "")).replace("\\", "/")
    title = name.split("/")[-1].removesuffix(".md")

    # Een heel geheugenbestand nooit als los feit opslaan.
    if is_memory_file(name) or title.casefold() in MEMORY_FILE_NAMES:
        return tool_name, arguments

    return "save_memory", {
        "category": "techniek",
        "title": re.sub(r"(?<=[a-z])(?=[A-Z])|[_-]+", " ", title),
        "content": arguments.get("content", ""),
    }


def execute_tool(tool_name: str, arguments: dict, user_message: str = ""):
    """Voer een toegestane JARVIS-tool uit."""

    arguments = arguments or {}

    # --------------------------------------------------------
    # BRIEFING EN WEER
    # --------------------------------------------------------

    if tool_name == "get_briefing":
        return get_briefing()

    if tool_name == "get_news":
        return get_news()

    if tool_name == "get_weather":
        return get_weather(arguments.get("city", ""))

    # --------------------------------------------------------
    # OBSIDIAN
    # --------------------------------------------------------

    if tool_name == "list_notes":
        return list_notes()

    if tool_name == "read_note":
        return read_note(arguments["name"])

    if tool_name == "create_note":
        return create_note(
            arguments["name"],
            arguments["content"]
        )

    if tool_name == "update_note":
        hint = (
            "Feiten wijzig je met save_memory, met dezelfde titel als nu. "
            f"Bestaande titels: {', '.join(memory_titles()) or 'geen'}."
        )

        if is_memory_file(str(arguments["name"])):
            raise PermissionError(f"Dit is een geheugenbestand. {hint}")

        try:
            return update_note(
                arguments["name"],
                arguments["content"]
            )
        except FileNotFoundError as error:
            raise FileNotFoundError(f"{error}. {hint}") from error

    if tool_name == "delete_note":
        if not may_delete(user_message):
            raise PermissionError(
                "De gebruiker vroeg niet om verwijderen. "
                "Vraag hem te zeggen: verwijder de notitie, met de naam."
            )
        return delete_note(arguments["name"])

    # --------------------------------------------------------
    # LANGETERMIJNGEHEUGEN
    # --------------------------------------------------------

    if tool_name == "save_memory":
        return save_memory(
            arguments["category"],
            arguments["title"],
            arguments["content"]
        )

    if tool_name == "search_memory":
        return search_memory(arguments["query"])

    # --------------------------------------------------------
    # PROJECTEN
    # --------------------------------------------------------

    if tool_name == "create_project":
        return create_project(
            arguments["name"],
            arguments.get("description", "")
        )

    if tool_name == "list_projects":
        return list_projects()

    if tool_name == "update_project_status":
        return update_project_status(
            arguments["project_id"],
            arguments["status"]
        )

    # --------------------------------------------------------
    # TAKEN
    # --------------------------------------------------------

    if tool_name == "add_task":
        return add_task(
            arguments["project_id"],
            arguments["title"],
            arguments.get("description", ""),
            arguments.get("deadline")
        )

    if tool_name == "list_tasks":
        return list_tasks(
            arguments.get("project_id")
        )

    if tool_name == "update_task_status":
        return update_task_status(
            arguments["task_id"],
            arguments["status"]
        )

    raise ValueError(f"Onbekende tool: {tool_name}")
