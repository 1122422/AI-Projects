"""Begroeting, briefing en weer."""

import random
import shutil
from datetime import datetime

from xml.etree import ElementTree

import httpx

from config import WEATHER_CITY
from long_term_memory import memory_titles
from project_manager import list_tasks
from translate import to_english
from websearch import news_search

# Weercodes van Open-Meteo (WMO).
WEATHER_CODES = {
    0: "clear", 1: "mainly clear", 2: "partly cloudy", 3: "overcast",
    45: "fog", 48: "freezing fog", 51: "light drizzle", 53: "drizzle",
    55: "heavy drizzle", 56: "freezing drizzle", 57: "freezing drizzle",
    61: "light rain", 63: "rain", 65: "heavy rain", 66: "freezing rain",
    67: "freezing rain", 71: "light snow", 73: "snow", 75: "heavy snow",
    77: "snow grains", 80: "light showers", 81: "showers", 82: "heavy showers",
    85: "snow showers", 86: "heavy snow showers", 95: "thunderstorms",
    96: "thunderstorms with hail", 99: "thunderstorms with hail",
}


def open_tasks() -> list:
    """Open taken, de eerstvolgende deadline eerst."""
    tasks = [t for t in list_tasks() if t["status"] != "afgerond"]
    return sorted(tasks, key=lambda t: (not t["deadline"], t["deadline"] or ""))


def day_part(hour: int) -> str:
    if 5 <= hour < 12:
        return "Good morning"
    if 12 <= hour < 18:
        return "Good afternoon"
    return "Good evening"


def greeting(now: datetime | None = None) -> str:
    now = now or datetime.now()

    if now.hour < 5:
        opening = "Still up, sir? I shan't tell anyone."
    else:
        opening = f"{day_part(now.hour)}, sir."

    tasks = open_tasks()

    if not tasks:
        rest = random.choice([
            "All systems are online and your task list is, remarkably, empty.",
            "All systems are online. Nothing is outstanding.",
        ])
    else:
        count = "one open task" if len(tasks) == 1 else f"{len(tasks)} open tasks"
        rest = f"All systems are online. You have {count}"
        title = to_english(tasks[0]["title"])
        rest += f"; first on the list is {title}." if title else "."

    return f"{opening} It is {now:%H:%M}. {rest}"


def get_briefing() -> dict:
    disk = shutil.disk_usage(".")
    return {
        "instruction": "Translate all task and project names into English.",
        "time": datetime.now().strftime("%A %d %B, %H:%M"),
        "open_tasks": [
            {key: t[key] for key in ("title", "project_name", "status", "deadline")}
            for t in open_tasks()[:8]
        ],
        "memory_facts": len(memory_titles()),
        "free_disk_gb": round(disk.free / 1e9),
        "default_city": WEATHER_CITY or None,
    }


def get_weather(city: str = "") -> dict:
    """Actueel weer via Open-Meteo (gratis, zonder sleutel)."""
    city = (city or WEATHER_CITY).strip()

    if not city:
        raise ValueError(
            "No city given. Use search_memory for the home location; "
            "if there is none, ask the user which city."
        )

    found = httpx.get(
        "https://geocoding-api.open-meteo.com/v1/search",
        params={"name": city, "count": 1},
        timeout=6,
    )
    found.raise_for_status()
    places = found.json().get("results")

    if not places:
        raise ValueError(f"City not found: {city}")

    response = httpx.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": places[0]["latitude"],
            "longitude": places[0]["longitude"],
            "current": "temperature_2m,weather_code,wind_speed_10m",
        },
        timeout=6,
    )
    response.raise_for_status()
    current = response.json()["current"]

    return {
        "city": places[0]["name"],
        "country": places[0].get("country"),
        "temperature_c": current["temperature_2m"],
        "conditions": WEATHER_CODES.get(current["weather_code"], "unknown"),
        "wind_kmh": current["wind_speed_10m"],
    }


NEWS_FEED = "https://feeds.bbci.co.uk/news/world/rss.xml"


def get_news(topic: str = "") -> dict:
    """Nieuws over een onderwerp van allerlei sites; zonder onderwerp BBC World."""
    topic = str(topic).strip()

    if topic:
        headlines = news_search(topic)

        if not headlines:
            raise ValueError(f"No recent news found about {topic}.")

        return {"topic": topic, "headlines": headlines}

    response = httpx.get(NEWS_FEED, timeout=6, follow_redirects=True)
    response.raise_for_status()
    items = ElementTree.fromstring(response.content).findall("./channel/item")

    headlines = [
        {
            "title": item.findtext("title", "").strip(),
            "summary": item.findtext("description", "").strip(),
        }
        for item in items[:5]
    ]

    if not headlines:
        raise ValueError("The news feed returned no headlines.")

    return {"source": "BBC News", "headlines": headlines}
