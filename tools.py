
from obsidian import (
    list_notes,
    read_note,
    create_note,
    update_note,
    delete_note,
    may_delete,
)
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


def execute_tool(tool_name: str, arguments: dict, user_message: str = ""):
    """Voer een toegestane JARVIS-tool uit."""

    arguments = arguments or {}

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
