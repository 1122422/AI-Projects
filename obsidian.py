
from datetime import datetime
from pathlib import Path
import re
import shutil

VAULT_PATH = Path(r"C:\Users\Jamie\JARVIS-Memory").resolve()

BACKUP_FOLDER = ".backups"

DELETE_WORDS = re.compile(
    r"\b(verwijder\w*|wis|wissen|delete|remove|gooi\b.*\bweg|weggooien)\b",
    re.IGNORECASE,
)


def may_delete(message: str) -> bool:
    """Vraagt het bericht van de gebruiker om verwijderen?"""
    return bool(DELETE_WORDS.search(message))


def get_note_path(name: str) -> Path:
    """Controleer of een notitie binnen de vault blijft."""
    if not name or Path(name).is_absolute():
        raise ValueError("Ongeldige notitienaam.")

    if not name.endswith(".md"):
        name += ".md"

    path = (VAULT_PATH / name).resolve()

    if not path.is_relative_to(VAULT_PATH):
        raise ValueError("Toegang buiten de vault is niet toegestaan.")

    if any(part.startswith(".") for part in path.relative_to(VAULT_PATH).parts):
        raise ValueError("Verborgen mappen zijn niet toegankelijk.")

    return path


def existing_note(name: str) -> Path:
    path = get_note_path(name)

    if not path.is_file():
        raise FileNotFoundError(f"Notitie niet gevonden: {name}")

    return path


def backup_note(path: Path) -> None:
    """Bewaar de huidige versie in de verborgen map met kopieën."""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    relative = path.relative_to(VAULT_PATH)
    target = VAULT_PATH / BACKUP_FOLDER / relative.parent / f"{relative.stem}.{stamp}.md"

    # Nooit een eerdere kopie overschrijven.
    number = 1
    while target.exists():
        target = target.with_name(f"{relative.stem}.{stamp}-{number}.md")
        number += 1

    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, target)


def list_notes():
    """Geef alle Markdown-notities terug."""
    notes = (path.relative_to(VAULT_PATH) for path in VAULT_PATH.rglob("*.md"))

    return [
        str(note)
        for note in notes
        if not any(part.startswith(".") for part in note.parts)
    ]


def read_note(name: str):
    """Lees een bestaande notitie."""
    return existing_note(name).read_text(encoding="utf-8")


def create_note(name: str, content: str):
    """Maak een nieuwe notitie zonder bestaande te overschrijven."""
    path = get_note_path(name)

    if path.exists():
        raise FileExistsError("Deze notitie bestaat al.")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")

    return f"Notitie aangemaakt: {name}"


def update_note(name: str, content: str):
    """Vervang de inhoud van een notitie; de oude versie blijft bewaard."""
    path = existing_note(name)

    if not content.strip():
        raise ValueError("De nieuwe inhoud mag niet leeg zijn.")

    backup_note(path)
    path.write_text(content, encoding="utf-8")

    return f"Notitie bijgewerkt: {name}"


def delete_note(name: str):
    """Haal een notitie weg; er blijft een kopie bewaard."""
    path = existing_note(name)
    backup_note(path)
    path.unlink()

    return f"Notitie verwijderd: {name}. Er is een kopie bewaard."
