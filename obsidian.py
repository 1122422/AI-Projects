
from pathlib import Path

VAULT_PATH = Path(r"C:\Users\Jamie\JARVIS-Memory").resolve()


def get_note_path(name: str) -> Path:
    """Controleer of een notitie binnen de vault blijft."""
    if not name or Path(name).is_absolute():
        raise ValueError("Ongeldige notitienaam.")

    if not name.endswith(".md"):
        name += ".md"

    path = (VAULT_PATH / name).resolve()

    if not path.is_relative_to(VAULT_PATH):
        raise ValueError("Toegang buiten de vault is niet toegestaan.")

    return path


def list_notes():
    """Geef alle Markdown-notities terug."""
    return [
        str(path.relative_to(VAULT_PATH))
        for path in VAULT_PATH.rglob("*.md")
    ]


def read_note(name: str):
    """Lees een bestaande notitie."""
    path = get_note_path(name)

    if not path.is_file():
        raise FileNotFoundError(f"Notitie niet gevonden: {name}")

    return path.read_text(encoding="utf-8")


def create_note(name: str, content: str):
    """Maak een nieuwe notitie zonder bestaande te overschrijven."""
    path = get_note_path(name)

    if path.exists():
        raise FileExistsError("Deze notitie bestaat al.")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")

    return f"Notitie aangemaakt: {name}"
