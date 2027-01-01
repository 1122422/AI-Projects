
import aiosqlite

DB_PATH = "jarvis_memory.db"


async def initialize_memory():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.commit()


async def save_message(role: str, content: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO conversations (role, content) VALUES (?, ?)",
            (role, content)
        )
        await db.commit()


async def get_recent_messages(limit: int = 10, max_age_hours: int = 3):
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """
            SELECT role, content
            FROM conversations
            WHERE timestamp >= datetime('now', ?)
            ORDER BY id DESC
            LIMIT ?
            """,
            (f"-{max_age_hours} hours", limit)
        )
        rows = await cursor.fetchall()

    return [
        {"role": role, "content": content}
        for role, content in reversed(rows)
    ]
