
from datetime import datetime
from pathlib import Path
import re

from obsidian import VAULT_PATH, backup_note


# ============================================================
# CONFIGURATIE
# ============================================================

MEMORY_FILES = {
    "projecten": "JARVIS-Geheugen/Projecten.md",
    "techniek": "JARVIS-Geheugen/Technische-Kennis.md",
    "voorkeuren": "JARVIS-Geheugen/Werkvoorkeuren.md",
}

KNOWLEDGE_FOLDER = "JARVIS-Geheugen/Kennis"

CATEGORY_ALIASES = {
    "project": "projecten",
    "projecten": "projecten",
    "projectinformatie": "projecten",
    "technology": "techniek",
    "technical": "techniek",
    "techniek": "techniek",
    "preference": "voorkeuren",
    "preferences": "voorkeuren",
    "voorkeur": "voorkeuren",
    "voorkeuren": "voorkeuren",
}

TOPICS = {
    "Python": r"(?<![\w\[])Python(?![\w\]])",
    "Ollama": r"(?<![\w\[])Ollama(?![\w\]])",
    "Obsidian": r"(?<![\w\[])Obsidian(?![\w\]])",
    "gpt-oss-20b": r"(?<![\w\[])gpt-oss(?::20b|-20b)(?![\w\]])",
    "FastAPI": r"(?<![\w\[])FastAPI(?![\w\]])",
    "SQLite": r"(?<![\w\[])SQLite(?![\w\]])",
}

# Codeblokken: met ``` of ~~~, of vier spaties ingesprongen (geen lijstpunt).
CODE_BLOCKS = (
    r"```.*?(?:```|\Z)"
    r"|~~~.*?(?:~~~|\Z)"
    r"|(?m:^(?:[ ]{4}|\t)(?![ \t]*(?:[-*+]|\d+\.)[ \t])[^\n]*)"
)

# Stukken tekst waarin nooit links komen.
PROTECTED = re.compile(
    CODE_BLOCKS + r"""
    | `[^`\n]*`                           # code in de regel
    | \[\[[^\]]*\]\]                       # bestaande wikilink
    | \[[^\]\n]*\]\([^)\n]*\)              # Markdown-link
    | \S*[\\/]\S*                          # URL of pad
    | \b[\w-]+\.(?:py|js|json|md|toml|ya?ml|db|txt|bat|exe)\b   # bestandsnaam
    | \b(?:python3?|sqlite3?|fastapi)[ \t]+-{1,2}\w\S*             # commando met optie
    | \bpython3?[ \t]+[\w.-]+\.py\b                              # python-script
    | \b(?:pip3?|npm|winget|apt)[ \t]+(?:install|uninstall|show)\b[^\n.,;]*  # installeren
    | \bollama[ \t]+(?:ps|pull|run|list|serve)\b[^\n.,;]*         # ollama-commando
    """,
    re.VERBOSE | re.DOTALL | re.IGNORECASE,
)

FENCE = re.compile(CODE_BLOCKS, re.DOTALL)

STOP_WORDS = {
    "de", "het", "een", "en", "of", "in", "op", "aan",
    "van", "voor", "met", "bij", "naar", "is", "zijn",
    "was", "wordt", "worden", "dat", "dit", "die", "deze",
    "hoe", "wat", "waar", "welke", "kan", "kunnen",
    "ik", "mijn", "je", "jij", "we", "wij", "het",
    "the", "a", "an", "and", "or", "of", "to", "for",
    "with", "is", "are", "was", "were", "how", "what",
    "which", "this", "that", "my", "your",
}


# ============================================================
# ALGEMENE HULPFUNCTIES
# ============================================================

def safe_path(relative_path: str) -> Path:
    """Voorkom dat bestanden buiten de Obsidian-vault worden benaderd."""

    vault = VAULT_PATH.resolve()
    path = (vault / relative_path).resolve()

    if not path.is_relative_to(vault):
        raise ValueError("Ongeldig geheugenpad.")

    return path


def current_timestamp() -> str:
    return datetime.now().astimezone().strftime(
        "%Y-%m-%d %H:%M"
    )


def normalize_text(value: str) -> str:
    return " ".join(value.casefold().split())


def tokenize(text: str) -> list:
    """Verdeel tekst in bruikbare zoekwoorden."""

    words = re.findall(
        r"[^\W_]+(?:[-:][^\W_]+)*",
        text.casefold(),
        flags=re.UNICODE
    )

    return [
        word for word in words
        if word not in STOP_WORDS and len(word) > 1
    ]


def clean_link_title(title: str) -> str:
    """Maak een veilige Obsidian-linktitel."""

    title = str(title).strip()
    title = title.replace("[", "").replace("]", "")
    title = title.replace("\n", " ").replace("\r", " ")

    if not title or len(title) > 150:
        raise ValueError("Ongeldige titel voor Obsidian-link.")

    return title


# ============================================================
# OBSIDIAN-LINKS
# ============================================================

def make_wikilinks(content: str) -> str:
    """Maak links, maar niet in code, URL's, paden of bestaande links."""

    pieces = []
    position = 0

    for protected in PROTECTED.finditer(content):
        pieces.append(link_topics(content[position:protected.start()]))
        pieces.append(protected.group())
        position = protected.end()

    pieces.append(link_topics(content[position:]))

    return "".join(pieces)


def link_topics(content: str) -> str:
    for name, pattern in TOPICS.items():
        content = re.sub(
            pattern,
            lambda match: f"[[{name}]]",
            content,
            flags=re.IGNORECASE,
        )

    return content


def extract_topic_content(content: str, topic: str) -> str:
    """Haal alleen zinnen op die bij een specifiek onderwerp horen."""

    pattern = TOPICS.get(topic)

    if not pattern:
        return ""

    # Splits tekst op zinsgrenzen en regeleinden.
    parts = re.split(
        r"(?<=[.!?])\s+|[\r\n]+",
        FENCE.sub("", content)
    )

    relevant_parts = []

    for part in parts:
        part = part.strip()

        if not part:
            continue

        if re.search(pattern, PROTECTED.sub(" ", part), flags=re.IGNORECASE)\
                or f"[[{topic}]]".casefold() in part.casefold():
            relevant_parts.append(part)

    # Verwijder dubbele zinnen.
    unique_parts = list(dict.fromkeys(relevant_parts))

    return "\n".join(unique_parts)



def extract_wikilinks(content: str) -> list:
    """Haal gekoppelde notitienamen uit Obsidian-links."""

    matches = re.findall(
        r"\[\[([^\]|#]+)",
        content
    )

    return list(dict.fromkeys(
        match.strip() for match in matches if match.strip()
    ))


def comparable(text: str) -> str:
    return normalize_text(text.replace("[[", "").replace("]]", ""))


def has_entry(existing: str, header: str, content: str) -> bool:
    """Staat precies deze inhoud al als losse vermelding in de notitie?"""
    entries = re.split(header, existing, flags=re.MULTILINE)[1:]

    return comparable(content) in (comparable(entry) for entry in entries)


# Woorden die niets zeggen over het onderwerp van een titel.
TITLE_NOISE = {
    "user", "gebruiker", "jamie", "mijn", "my", "the", "de", "het",
    "een", "a", "an", "current", "huidige", "used", "gebruikte",
}

ENTRY_HEADER = re.compile(r"^## (.*)\n\*Opgeslagen: .*\*$", re.MULTILINE)


def subject(title: str) -> set:
    words = re.findall(r"\w+", re.sub(r"['’]s\b", "", title.casefold()))

    words = ["version" if word == "versie" else word for word in words]

    return set(words) - TITLE_NOISE


def split_subject(text: str, title: str):
    """Haal vermeldingen over hetzelfde onderwerp uit een geheugenbestand."""
    headers = list(ENTRY_HEADER.finditer(text))
    ends = [header.start() for header in headers[1:]] + [len(text)]
    kept = text[:headers[0].start()] if headers else text
    removed = []

    for header, end in zip(headers, ends):
        if subject(title) and subject(header.group(1)) == subject(title):
            removed.append(text[header.end():end].strip())
        else:
            kept += text[header.start():end]

    return kept, removed


def memory_titles() -> list:
    """Alle titels die nu in het geheugen staan."""
    titles = []

    for relative_path in MEMORY_FILES.values():
        path = safe_path(relative_path)

        if path.is_file():
            titles += ENTRY_HEADER.findall(path.read_text(encoding="utf-8"))

    return titles


def is_memory_file(name: str) -> bool:
    first_part = name.replace("\\", "/").lstrip("./").split("/")[0]

    return first_part.casefold() == "jarvis-geheugen"


def forget_in_knowledge_notes(old_content: str):
    """Haal een verouderde aantekening ook uit de kennisnotities."""
    for topic in TOPICS:
        outdated = extract_topic_content(old_content, topic)
        path = safe_path(f"{KNOWLEDGE_FOLDER}/{topic}.md")

        if not outdated or not path.is_file():
            continue

        existing = path.read_text(encoding="utf-8")
        blocks = re.split(r"(?m)^(?=### Bijgewerkt: )", existing)
        kept = blocks[:1] + [
            block for block in blocks[1:]
            if comparable(block.split("\n", 1)[1]) != comparable(outdated)
        ]

        if len(kept) != len(blocks):
            backup_note(path)
            path.write_text("".join(kept), encoding="utf-8")


# ============================================================
# KENNISNOTITIES
# ============================================================

def create_knowledge_note(
    topic: str,
    source_title: str,
    content: str = ""
):
    """Maak een kennisnotitie of vul deze veilig aan."""

    topic = str(topic).strip()
    source_title = clean_link_title(source_title)
    content = make_wikilinks(str(content).strip())

    if not topic or len(topic) > 80:
        raise ValueError("Ongeldige onderwerpnaam.")

    if topic.startswith(".") or "/" in topic or "\\" in topic:
        raise ValueError("Ongeldige onderwerpnaam.")

    filename = re.sub(
        r'[<>:"/\\|?*]',
        "",
        topic
    ).strip()

    if not filename:
        raise ValueError("Ongeldige onderwerpnaam.")

    folder = safe_path(KNOWLEDGE_FOLDER)
    folder.mkdir(parents=True, exist_ok=True)

    path = safe_path(
        f"{KNOWLEDGE_FOLDER}/{filename}.md"
    )

    is_new = not path.exists()

    if is_new:
        existing = (
            f"# {topic}\n\n"
            "## Gerelateerd aan\n\n"
            "## Aantekeningen\n"
        )
    else:
        existing = path.read_text(encoding="utf-8")

    original = existing
    source_link = f"- [[{source_title}]]"

    if source_link.casefold() not in existing.casefold():
        if "## Gerelateerd aan" not in existing:
            existing += "\n## Gerelateerd aan\n"

        existing = existing.replace(
            "## Gerelateerd aan",
            f"## Gerelateerd aan\n\n{source_link}",
            1
        )

    if content and not has_entry(existing, r"^### Bijgewerkt: .*$", content):

        if "## Aantekeningen" not in existing:
            existing += "\n## Aantekeningen\n"

        existing += (
            f"\n### Bijgewerkt: {current_timestamp()}\n\n"
            f"{content}\n"
        )

    if not is_new and existing != original:
        backup_note(path)

    path.write_text(existing, encoding="utf-8")

    return f"Kennisnotitie bijgewerkt: {filename}.md"


# ============================================================
# LANGETERMIJNGEHEUGEN OPSLAAN
# ============================================================


def save_memory(
    category: str,
    title: str,
    content: str
):
    """Bewaar informatie en werk relevante kennisnotities bij."""

    category = CATEGORY_ALIASES.get(
        str(category).strip().lower(),
        str(category).strip().lower()
    )

    title = str(title).strip()
    content = str(content).strip()

    # Het model verzint soms eigen categorieën; dan gaat er niets verloren.
    if category not in MEMORY_FILES:
        category = "techniek"

    if not title or not content:
        raise ValueError(
            "Titel en inhoud mogen niet leeg zijn."
        )

    title = clean_link_title(title)

    relative_path = MEMORY_FILES[category]
    path = safe_path(relative_path)

    path.parent.mkdir(parents=True, exist_ok=True)

    is_new = not path.exists()

    if is_new:
        path.write_text(
            f"# {category.capitalize()}\n",
            encoding="utf-8"
        )

    linked_content = make_wikilinks(content)
    existing = path.read_text(encoding="utf-8")

    # Een nieuw feit over hetzelfde onderwerp vervangt het oude,
    # ook als het eerder in een andere categorie stond.
    replaced = []

    for other_path in MEMORY_FILES.values():
        other = safe_path(other_path)

        if not other.is_file():
            continue

        text = other.read_text(encoding="utf-8")
        kept, removed = split_subject(text, title)
        removed = [
            old for old in removed
            if comparable(old) != comparable(linked_content)
        ]

        if removed:
            backup_note(other)
            other.write_text(kept, encoding="utf-8")
            replaced += removed

    existing = path.read_text(encoding="utf-8")

    for old in replaced:
        forget_in_knowledge_notes(old)

    # Voorkom dubbele informatie in het hoofdbestand.
    if has_entry(existing, r"^## .*\n\*Opgeslagen: .*\*$", linked_content):
        return (
            f"Deze informatie staat al in {relative_path}. "
            "Geen dubbele vermelding toegevoegd."
        )

    entry = (
        f"\n## {title}\n"
        f"*Opgeslagen: {current_timestamp()}*\n\n"
        f"{linked_content}\n"
    )

    if not is_new:
        backup_note(path)

    with path.open("a", encoding="utf-8") as file:
        file.write(entry)

    updated_notes = []

    # Werk alleen kennisnotities bij waarvoor relevante zinnen bestaan.
    for topic in TOPICS:

        topic_content = extract_topic_content(
            content,
            topic
        )

        if not topic_content:
            continue

        topic_content = make_wikilinks(topic_content)

        result = create_knowledge_note(
            topic,
            title,
            topic_content
        )

        updated_notes.append(result)

    result_text = " ".join(updated_notes)

    if replaced:
        result_text += (
            " Vervangen, de oude inhoud was: " + " | ".join(replaced)
            + ". Staat daar iets in dat nog klopt, bewaar dat dan opnieuw."
        )

    return (
        f"Geheugen opgeslagen in {relative_path}. "
        f"{result_text}"
    )


# ============================================================
# SLIM ZOEKEN
# ============================================================

def count_word(word: str, text: str) -> int:
    """Tel alleen hele woorden."""
    pattern = rf"(?<![^\W_]){re.escape(word)}(?![^\W_])"

    return len(re.findall(pattern, text))


def calculate_relevance(
    query: str,
    relative_path: str,
    content: str
):
    """Bereken een eenvoudige relevantiescore."""

    terms = list(dict.fromkeys(tokenize(query)))

    if not terms:
        return 0, []

    score = 0
    matched = []

    path_lower = relative_path.casefold()
    content_lower = content.casefold()

    filename = Path(relative_path).stem.casefold()

    for term in terms:

        found = False

        if count_word(term, filename):
            score += 6
            found = True

        if count_word(term, path_lower):
            score += 4
            found = True

        occurrences = count_word(term, content_lower)

        if occurrences:
            score += min(occurrences, 5) * 2
            found = True

        if found:
            matched.append(term)

    if count_word(query.casefold(), content_lower):
        score += 10

    return score, matched


def search_memory(query: str):
    """
    Zoek in het volledige JARVIS-geheugen.

    Zoekt op meerdere woorden, rangschikt resultaten
    en voegt rechtstreeks gekoppelde kennisnotities toe.
    """

    query = str(query).strip()

    if not query:
        return []

    terms = tokenize(query)

    if not terms:
        return []

    root = safe_path("JARVIS-Geheugen")

    if not root.is_dir():
        return []

    results = []
    found_paths = set()

    # --------------------------------------------------------
    # FASE 1: Doorzoek alle Markdown-bestanden.
    # --------------------------------------------------------

    for path in root.rglob("*.md"):

        if not path.is_file():
            continue

        resolved = path.resolve()

        if not resolved.is_relative_to(VAULT_PATH.resolve()):
            continue

        try:
            content = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue

        relative_path = str(
            path.relative_to(VAULT_PATH.resolve())
        )

        score, matched = calculate_relevance(
            query,
            relative_path,
            content
        )

        if score <= 0:
            continue

        found_paths.add(resolved)

        results.append({
            "file": relative_path,
            "content": content,
            "score": score,
            "matched_terms": matched,
            "result_type": "direct"
        })

    # --------------------------------------------------------
    # FASE 2: Zoek gekoppelde kennisnotities.
    # --------------------------------------------------------

    direct_results = sorted(
        results,
        key=lambda item: item["score"],
        reverse=True
    )

    for result in direct_results[:5]:

        links = extract_wikilinks(result["content"])

        for link in links:

            # Alleen veilige, eenvoudige notitienamen.
            if (
                not link
                or "/" in link
                or "\\" in link
                or link.startswith(".")
            ):
                continue

            linked_path = safe_path(
                f"{KNOWLEDGE_FOLDER}/{link}.md"
            )

            if not linked_path.is_file():
                continue

            if linked_path.resolve() in found_paths:
                continue

            try:
                linked_content = linked_path.read_text(
                    encoding="utf-8"
                )
            except (OSError, UnicodeError):
                continue

            relative_path = str(
                linked_path.relative_to(VAULT_PATH.resolve())
            )

            found_paths.add(linked_path.resolve())

            results.append({
                "file": relative_path,
                "content": linked_content,
                "score": 1,
                "matched_terms": [],
                "result_type": "related"
            })

    # --------------------------------------------------------
    # FASE 3: Sorteer op relevantie.
    # --------------------------------------------------------

    results.sort(
        key=lambda item: (
            item["score"],
            item["result_type"] == "direct"
        ),
        reverse=True
    )

    # Beperk het aantal resultaten.
    return results[:10]
