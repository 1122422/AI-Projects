"""Zoeken op internet (DuckDuckGo, zonder sleutel) en een pagina lezen."""

import ipaddress
import socket
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

import httpx

MAX_BYTES = 1_000_000
MAX_TEXT = 3000

# Alleen adressen die uit een zoekresultaat komen mogen gelezen worden.
_found_urls = set()


def web_search(query: str) -> dict:
    query = str(query).strip()

    if not query:
        raise ValueError("The search query is empty.")

    # Pas hier laden: zonder dit pakket start JARVIS gewoon.
    from ddgs import DDGS

    results = [
        {
            "title": item.get("title", ""),
            "url": item.get("href", ""),
            "snippet": item.get("body", "")[:300],
        }
        for item in DDGS(timeout=8).text(query, max_results=5)
    ]

    if not results:
        raise ValueError("The search returned nothing.")

    _found_urls.update(item["url"] for item in results)
    return {"results": results}


def news_search(topic: str) -> list:
    """Nieuwsberichten van allerlei sites over een onderwerp of land."""
    from ddgs import DDGS

    headlines = [
        {
            "title": item.get("title", ""),
            "source": item.get("source", ""),
            "date": str(item.get("date", ""))[:10],
            "summary": item.get("body", "")[:200],
            "url": item.get("url", ""),
        }
        for item in DDGS(timeout=8).news(topic, max_results=8, timelimit="w")
    ]

    _found_urls.update(item["url"] for item in headlines)
    return headlines


def check_public(url: str) -> None:
    """Weiger alles wat naar deze pc of het thuisnetwerk wijst."""
    parts = urlsplit(url)

    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError("Only web addresses can be read.")

    for info in socket.getaddrinfo(parts.hostname, None):
        if not ipaddress.ip_address(info[4][0].split("%")[0]).is_global:
            raise PermissionError("Local network addresses cannot be read.")


class TextExtractor(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "nav", "header", "footer", "form"}

    def __init__(self):
        super().__init__()
        self.skipping = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skipping += 1

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skipping:
            self.skipping -= 1

    def handle_data(self, data):
        if not self.skipping and data.strip():
            self.parts.append(data.strip())


def read_page(url: str) -> dict:
    if url not in _found_urls:
        raise PermissionError("Only pages from a search result can be read.")

    with httpx.Client(timeout=8) as client:
        # Doorverwijzingen zelf volgen, zodat elk adres gecontroleerd wordt.
        for _ in range(4):
            check_public(url)

            with client.stream("GET", url, headers={"User-Agent": "Mozilla/5.0"}) as response:
                if response.is_redirect:
                    url = urljoin(url, response.headers["location"])
                    continue

                response.raise_for_status()

                if "text" not in response.headers.get("content-type", ""):
                    raise ValueError("That page is not readable text.")

                body = b""

                for chunk in response.iter_bytes():
                    body += chunk

                    if len(body) > MAX_BYTES:
                        break

                encoding = response.encoding or "utf-8"
                break
        else:
            raise ValueError("Too many redirects.")

    extractor = TextExtractor()
    extractor.feed(body.decode(encoding, errors="replace"))

    return {"url": url, "text": " ".join(extractor.parts)[:MAX_TEXT]}
