
import sqlite3
from pathlib import Path
from datetime import datetime


# ============================================================
# CONFIGURATIE
# ============================================================

DB_PATH = Path(__file__).resolve().parent / "jarvis_projects.db"

PROJECT_STATUSES = {"actief", "gepauzeerd", "afgerond"}
TASK_STATUSES = {"te_doen", "bezig", "afgerond"}


# ============================================================
# DATABASE
# ============================================================

def get_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database():
    with get_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                description TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'actief',
                created_at TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'te_doen',
                deadline TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (project_id)
                    REFERENCES projects(id)
                    ON DELETE CASCADE
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_tasks_project
            ON tasks(project_id)
        """)


def timestamp():
    return datetime.now().astimezone().isoformat(
        timespec="seconds"
    )


# Initialiseer de database wanneer de module wordt geladen.
initialize_database()


# ============================================================
# PROJECTEN
# ============================================================

def create_project(name: str, description: str = ""):
    name = str(name).strip()
    description = str(description).strip()

    if not name or len(name) > 150:
        raise ValueError("Projectnaam moet 1 tot 150 tekens bevatten.")

    if len(description) > 5000:
        raise ValueError("Projectbeschrijving is te lang.")

    with get_connection() as connection:
        names = connection.execute("SELECT name FROM projects").fetchall()

    if any(row["name"].casefold() == name.casefold() for row in names):
        return {
            "success": False,
            "message": f"Project '{name}' bestaat al."
        }

    try:
        with get_connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO projects
                (name, description, status, created_at)
                VALUES (?, ?, 'actief', ?)
                """,
                (name, description, timestamp())
            )

            project_id = cursor.lastrowid

        return {
            "success": True,
            "project_id": project_id,
            "message": f"Project '{name}' aangemaakt."
        }

    except sqlite3.IntegrityError:
        return {
            "success": False,
            "message": f"Project '{name}' bestaat al."
        }


def list_projects():
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT
                p.id,
                p.name,
                p.description,
                p.status,
                p.created_at,
                COUNT(t.id) AS total_tasks,
                SUM(
                    CASE WHEN t.status = 'afgerond'
                    THEN 1 ELSE 0 END
                ) AS completed_tasks
            FROM projects p
            LEFT JOIN tasks t ON t.project_id = p.id
            GROUP BY p.id
            ORDER BY p.created_at DESC
        """).fetchall()

    return [dict(row) for row in rows]


def update_project_status(project_id: int, status: str):
    if status not in PROJECT_STATUSES:
        raise ValueError(
            f"Ongeldige projectstatus. Kies uit: {PROJECT_STATUSES}"
        )

    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE projects
            SET status = ?
            WHERE id = ?
            """,
            (status, project_id)
        )

    if cursor.rowcount == 0:
        return {"success": False, "message": "Project niet gevonden."}

    return {"success": True, "message": "Projectstatus bijgewerkt."}


# ============================================================
# TAKEN
# ============================================================

def add_task(
    project_id: int,
    title: str,
    description: str = "",
    deadline: str = None
):
    title = str(title).strip()
    description = str(description).strip()

    if not title or len(title) > 200:
        raise ValueError("Taaktitel moet 1 tot 200 tekens bevatten.")

    if len(description) > 5000:
        raise ValueError("Taakomschrijving is te lang.")

    if deadline:
        try:
            datetime.strptime(deadline, "%Y-%m-%d")
        except ValueError:
            raise ValueError("Deadline moet YYYY-MM-DD zijn.")

    with get_connection() as connection:

        project = connection.execute(
            "SELECT id FROM projects WHERE id = ?",
            (project_id,)
        ).fetchone()

        if project is None:
            return {
                "success": False,
                "message": f"Project {project_id} bestaat niet."
            }

        cursor = connection.execute(
            """
            INSERT INTO tasks
            (project_id, title, description, status, deadline, created_at)
            VALUES (?, ?, ?, 'te_doen', ?, ?)
            """,
            (
                project_id,
                title,
                description,
                deadline,
                timestamp()
            )
        )

        task_id = cursor.lastrowid

    return {
        "success": True,
        "task_id": task_id,
        "message": f"Taak '{title}' aangemaakt."
    }


def list_tasks(project_id: int = None):
    with get_connection() as connection:

        if project_id is None:
            rows = connection.execute("""
                SELECT
                    t.id,
                    t.project_id,
                    p.name AS project_name,
                    t.title,
                    t.description,
                    t.status,
                    t.deadline,
                    t.created_at
                FROM tasks t
                JOIN projects p ON p.id = t.project_id
                ORDER BY t.created_at DESC
            """).fetchall()

        else:
            rows = connection.execute(
                """
                SELECT
                    t.id,
                    t.project_id,
                    p.name AS project_name,
                    t.title,
                    t.description,
                    t.status,
                    t.deadline,
                    t.created_at
                FROM tasks t
                JOIN projects p ON p.id = t.project_id
                WHERE t.project_id = ?
                ORDER BY t.created_at DESC
                """,
                (project_id,)
            ).fetchall()

    return [dict(row) for row in rows]


def update_task_status(task_id: int, status: str):
    if status not in TASK_STATUSES:
        raise ValueError(
            f"Ongeldige taakstatus. Kies uit: {TASK_STATUSES}"
        )

    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE tasks
            SET status = ?
            WHERE id = ?
            """,
            (status, task_id)
        )

    if cursor.rowcount == 0:
        return {"success": False, "message": "Taak niet gevonden."}

    return {"success": True, "message": "Taakstatus bijgewerkt."}
