from datetime import datetime

import numpy as np
import pytest

import extras
from persona import build_system_prompt
from tools import execute_tool, tools_after_web
from voice_effects import clean_for_speech, jarvis_effect


def test_prompt_has_time_and_titles():
    prompt = build_system_prompt(["Python version"], datetime(2027, 1, 1, 3, 5))
    assert "Friday 01 January 2027, 03:05" in prompt
    assert "Python version" in prompt


def test_clean_for_speech():
    text = "**Done**, sir. See [[JARVIS|the index]] or https://a.b/c ✅"
    assert clean_for_speech(text) == "Done, sir. See the index or the link on your screen"


def test_effect_keeps_peak_and_adds_short_tail():
    tone = (np.sin(np.linspace(0, 2000, 22050)) * 20000).astype(np.int16)
    out = jarvis_effect(tone, 22050)
    assert out.dtype == np.int16
    assert out.size == tone.size + int(22050 * 0.018)
    assert abs(int(np.abs(out).max()) - int(np.abs(tone).max())) <= 1
    assert jarvis_effect(np.zeros(100, np.int16), 22050).max() == 0


def test_greeting_without_and_with_tasks(db, monkeypatch):
    monkeypatch.setattr(extras, "to_english", lambda title: title)
    noon = datetime(2027, 1, 1, 12, 20)
    assert extras.greeting(noon).startswith("Good afternoon, sir. It is 12:20.")
    monkeypatch.setattr(extras, "list_tasks", lambda: [
        {"title": "Later", "status": "bezig", "deadline": None},
        {"title": "Report", "status": "te_doen", "deadline": "2027-01-05"},
        {"title": "Done", "status": "afgerond", "deadline": "2027-01-01"},
    ])
    assert "2 open tasks; first on the list is Report." in extras.greeting(noon)


def test_weather_needs_city(monkeypatch):
    monkeypatch.setattr(extras, "WEATHER_CITY", "")
    with pytest.raises(ValueError, match="which city"):
        execute_tool("get_weather", {})


@pytest.mark.parametrize("written, spoken", [
    ("Open jarvis.py.", "Open jarvis."),
    ("See desktop/main.py", "See main"),
    (r"In C:\Users\Jamie\AI-Projects.", "In AI-Projects."),
    ("e.g. 21°C and 18 km/h", "for example 21 degrees Celsius and 18 kilometres per hour"),
    ("R&D uses 64 GB, on/off, 24/7.", "R and D uses 64 gigabytes, on or off, 24 7."),
    ("Due 2027-01-05 at 12:05.", "Due 5 January 2027 at 12 oh 5."),
    ("Running gpt-oss:20b -> €12.50", "Running GPT O S S 20 B to 12 euros 50"),
    ("Go to www.google.com.", "Go to the link on your screen."),
    ("Python 3.13 and Node.js", "Python 3.13 and Node JS"),
    ("A 23\u2011km\u2011hour wind.", "A 23 kilometres per hour wind."),
])
def test_written_forms_are_spoken_naturally(written, spoken):
    assert clean_for_speech(written) == spoken


def test_greeting_translates_or_leaves_out_title(db, monkeypatch):
    noon = datetime(2027, 1, 1, 12, 20)
    monkeypatch.setattr(extras, "list_tasks", lambda: [
        {"title": "Spraakherkenning bouwen", "status": "bezig", "deadline": None},
    ])
    monkeypatch.setattr(extras, "to_english", lambda title: "Build speech recognition")
    assert extras.greeting(noon).endswith("first on the list is Build speech recognition.")
    monkeypatch.setattr(extras, "to_english", lambda title: None)
    assert extras.greeting(noon).endswith("You have one open task.")


def test_news_gives_top_headlines(monkeypatch):
    items = "".join(
        f"<item><title>Story {n}</title><description>About {n}</description></item>"
        for n in range(8)
    )
    xml = f"<rss><channel>{items}</channel></rss>".encode()
    request = extras.httpx.Request("GET", extras.NEWS_FEED)
    monkeypatch.setattr(extras.httpx, "get", lambda *a, **k: extras.httpx.Response(
        200, content=xml, request=request))
    news = execute_tool("get_news", {})
    assert [h["title"] for h in news["headlines"]] == [f"Story {n}" for n in range(5)]


def test_search_then_only_found_pages_can_be_read(monkeypatch):
    import sys
    import types
    import websearch

    class FakeDDGS:
        def __init__(self, **kwargs):
            pass

        def text(self, query, **kwargs):
            return [{"title": "T", "href": "https://example.org/a", "body": "x" * 900}]

    monkeypatch.setitem(sys.modules, "ddgs", types.SimpleNamespace(DDGS=FakeDDGS))
    result = execute_tool("web_search", {"query": "jarvis"})
    assert result["results"][0]["url"] == "https://example.org/a"
    assert len(result["results"][0]["snippet"]) == 300
    with pytest.raises(PermissionError):
        websearch.read_page("https://example.org/other")


@pytest.mark.parametrize("url", [
    "http://127.0.0.1:8000/notes", "http://192.168.1.1/", "http://[::1]/",
])
def test_local_addresses_are_refused(url):
    import websearch
    with pytest.raises(PermissionError):
        websearch.check_public(url)


def test_web_content_cannot_write_unasked():
    names = ["save_memory", "create_note", "web_search"]
    tools = [{"function": {"name": n}} for n in names]
    left = [t["function"]["name"] for t in tools_after_web(tools, "Who won the race?")]
    assert left == ["web_search"]
    assert tools_after_web(tools, "Look it up and save it in a note") == tools


def test_page_text_without_scripts():
    import websearch
    parser = websearch.TextExtractor()
    parser.feed("<nav>menu</nav><p>Hello</p><script>bad()</script><p>world</p>")
    assert parser.parts == ["Hello", "world"]


def test_news_about_a_topic_uses_many_sites(monkeypatch):
    import sys
    import types
    import websearch

    class FakeDDGS:
        def __init__(self, **kwargs):
            pass

        def news(self, query, **kwargs):
            assert query == "Netherlands"
            return [{"title": "T", "source": "NL Times", "url": "https://example.org/n",
                     "date": "2027-01-01T10:00:00", "body": "B"}]

    monkeypatch.setitem(sys.modules, "ddgs", types.SimpleNamespace(DDGS=FakeDDGS))
    news = execute_tool("get_news", {"topic": "Netherlands"})
    assert news["headlines"][0]["source"] == "NL Times"
    assert "https://example.org/n" in websearch._found_urls
