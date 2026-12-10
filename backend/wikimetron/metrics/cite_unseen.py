"""Reference indicator based on one revision of Cite Unseen's enRspBlacklisted."""

import json
import logging
import os
import re
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit

import mwparserfromhell
import requests

from ..transport import SourceError, request_json
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)
SOURCE = "Cite Unseen/sources/enRSP"
SECTION = "enRspBlacklisted"
SOURCE_API = "https://meta.wikimedia.org/w/api.php"
CACHE_PATH = Path(os.getenv("WIKIREPERE_CITE_UNSEEN_CACHE", ".cache/cite_unseen.json"))
DAY = 86400
RETRY_DELAY = 300
_source_lock = Lock()
_article_lock = Lock()
_snapshot = None
_next_refresh = 0


def parse_page(api, **params):
    payload = request_json(
        api, params=dict(action="parse", format="json", formatversion=2, maxlag=5, **params),
    )
    if "parse" not in payload:
        raise ValueError(f"MediaWiki parse error: {payload.get('error', {}).get('code', 'missing parse')}")
    return payload["parse"]


def http_url(value):
    """Return a parsed web link, including protocol-relative links."""
    try:
        url = urlsplit("https:" + value if value.startswith("//") else value)
        if url.scheme in {"http", "https"} and url.hostname and url.username is None and not any(
            char.isspace() for char in url.netloc
        ):
            return url
    except ValueError:
        pass
    return None


def host(url):
    return url.hostname.rstrip(".").encode("idna").decode("ascii").lower()


def host_path_matches(url, value):
    rule = http_url(value if "://" in value or value.startswith("//") else "https://" + value)
    if not rule:
        raise ValueError("Invalid Cite Unseen domain rule")
    domain = host(rule)
    hostname = host(url)
    return (
        (hostname == domain or hostname.endswith("." + domain))
        and (not rule.port or url.port == rule.port)
        and (not rule.path or url.path.startswith(rule.path))
        and (not rule.query or url.query.startswith(rule.query))
    )


@dataclass(frozen=True)
class Rule:
    domain: str = ""
    url_string: str = ""
    exclusions: tuple[str, ...] = ()

    def matches(self, url):
        if self.domain and not host_path_matches(url, self.domain):
            return False
        normalized = url.geturl()
        if self.url_string and self.url_string not in normalized:
            return False
        return not any(
            host_path_matches(url, exclusion) if re.match(r"^(?:(?:https?:)?//)?[^/]+\.[^/]+", exclusion)
            else exclusion in normalized
            for exclusion in self.exclusions
        )


@dataclass(frozen=True)
class Snapshot:
    revision: int
    fetched_at: float
    rules: tuple[Rule, ...]


def extract_rules(wikitext):
    parsed = mwparserfromhell.parse(wikitext)
    headings = parsed.filter_headings()
    if len(headings) != 1 or str(headings[0].title).strip() != SECTION:
        raise ValueError("Unexpected Cite Unseen section")
    rules = []
    for template in parsed.filter_templates(recursive=False):
        if not template.name.matches("CULink"):
            continue
        params = {str(param.name).strip(): str(param.value).strip() for param in template.params}
        # Date, author and publisher conditions require verifiable reference metadata.
        # Keep the last complete snapshot if Cite Unseen introduces unsupported conditions.
        if set(params) - {"url", "url_str", "exclude"} or not (params.get("url") or params.get("url_str")):
            raise ValueError("Unsupported CULink rule")
        rule = Rule(params.get("url", ""), params.get("url_str", ""), tuple(params.get("exclude", "").split()))
        if rule.domain:
            host_path_matches(urlsplit("https://example.org"), rule.domain)
        rules.append(rule)
    if not rules:
        raise ValueError("Cite Unseen section has no usable rules")
    return tuple(dict.fromkeys(rules))


def fetch_snapshot():
    page = parse_page(SOURCE_API, page=SOURCE, prop="tocdata|revid")
    section, = (item for item in page["tocdata"]["sections"] if item["anchor"] == SECTION)
    revision = page["revid"]
    content = parse_page(SOURCE_API, oldid=revision, section=section["index"], prop="wikitext|revid")
    if content["revid"] != revision:
        raise ValueError("Cite Unseen revision changed")
    return Snapshot(revision, time.time(), extract_rules(content["wikitext"]))


def read_snapshot():
    data = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    rules = tuple(
        Rule(rule["domain"], rule["url_string"], tuple(rule["exclusions"])) for rule in data["rules"]
    )
    if not rules or not isinstance(data["revision"], int):
        raise ValueError("Invalid Cite Unseen cache")
    return Snapshot(data["revision"], float(data["fetched_at"]), rules)


def save_snapshot(snapshot):
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=CACHE_PATH.parent, delete=False) as file:
        temporary = Path(file.name)
        json.dump(asdict(snapshot), file)
    try:
        temporary.replace(CACHE_PATH)
    finally:
        temporary.unlink(missing_ok=True)


def get_snapshot():
    global _snapshot, _next_refresh
    with _source_lock:
        now = time.time()
        if now < _next_refresh:
            return _snapshot
        if _snapshot is None:
            try:
                _snapshot = read_snapshot()
            except (OSError, ValueError, KeyError, TypeError):
                pass
        if _snapshot and now - _snapshot.fetched_at < DAY:
            _next_refresh = _snapshot.fetched_at + DAY
            return _snapshot
        try:
            _snapshot = fetch_snapshot()
        except (SourceError, requests.RequestException, ValueError, KeyError, TypeError) as error:
            logger.warning("Cite Unseen snapshot unavailable: %s", error)
            _next_refresh = now + RETRY_DELAY
        else:
            _next_refresh = _snapshot.fetched_at + DAY
            try:
                save_snapshot(_snapshot)
            except OSError as error:
                logger.warning("Could not save Cite Unseen snapshot: %s", error)
        return _snapshot


def reference_links(html):
    """Yield the unique rendered footnote IDs and their usable web links."""
    seen = set()
    for note in BeautifulSoup(html, "html.parser").select("li[id^='cite_note-']"):
        identifier = note["id"]
        body = note.select_one(".reference-text, .mw-reference-text")
        if identifier in seen or body is None:
            continue
        seen.add(identifier)
        links = (http_url(link["href"]) for link in body.find_all("a", href=True))
        urls = tuple(dict.fromkeys(url for url in links if url))
        if urls:
            yield identifier, urls


def measure_references(html, snapshot):
    denominator = 0
    matching = []
    domains = set()
    for identifier, urls in reference_links(html):
        denominator += 1
        hits = [url for url in urls if any(rule.matches(url) for rule in snapshot.rules)]
        if hits:
            matching.append({"id": identifier, "urls": [url.geturl() for url in hits]})
            domains.update(host(url) for url in hits)
    return {
        "references_with_url": denominator,
        "matching_references": len(matching),
        "share": len(matching) / denominator if denominator else None,
        "matching_domains": sorted(domains),
        "references": matching,
    }


def analyze_references(titles, lang):
    snapshot = get_snapshot()
    if not snapshot:
        return {title: {"status": "source_unavailable"} for title in titles}
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", lang):
        return {title: {"status": "article_unavailable"} for title in titles}
    details = {}
    api = f"https://{lang}.wikipedia.org/w/api.php"
    for title in titles:
        try:
            with _article_lock:
                page = parse_page(api, page=title, redirects=1, prop="text|revid")
            measured = measure_references(page["text"], snapshot)
            details[title] = {
                **measured,
                "status": "ok",
                "article_revision": page["revid"],
                "source_revision": snapshot.revision,
                "source_fetched_at": snapshot.fetched_at,
                "source_stale": time.time() - snapshot.fetched_at >= DAY,
            }
        except (SourceError, requests.RequestException, ValueError, KeyError, TypeError, UnicodeError) as error:
            logger.warning("Cite Unseen analysis unavailable for %s: %s", title, error)
            details[title] = {"status": "article_unavailable"}
    return details
