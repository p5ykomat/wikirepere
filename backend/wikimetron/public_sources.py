"""Registry and daily snapshots for the link scanner."""

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
import logging
import os
from pathlib import Path
import re
from urllib.parse import quote, unquote, urlsplit

from bs4 import BeautifulSoup

from .editorial_models import atomic_json
from .metrics import cite_unseen
from .metrics.domaines_bloques import META, STRUCTURED, parse_rules
from .metrics.sources_discutees import FR, ODS, domain_from, parse_ods, source_page, source_url
from .transport import SourceError

logger = logging.getLogger(__name__)
IO_ERRORS = (SourceError, KeyError, TypeError, IndexError, ValueError, OSError)
CAMPAIGN = "Wikipédia:Noël sans IA"
CAMPAIGN_DAY = re.compile(r"/wiki/Wikipédia:Noël_sans_IA/([1-9]|[12][0-9]|3[01])_décembre")
CAMPAIGN_LABEL = re.compile(r"(\d{1,2})\s+déc\.\s+((?:[\w-]+\s*\.\s*)+[\w-]+)")


@dataclass(frozen=True)
class Source:
    key: str
    label: str
    scope: str
    kind: str
    wiki: str
    title: str
    format: str

    def public_url(self, wiki=None):
        site = wiki if self.scope == "local" and wiki else self.wiki
        url = f"{site}/wiki/{quote(self.title.replace(' ', '_'), safe=':/')}"
        return f"{url}#{cite_unseen.SECTION}" if self.format == "cite" else url


SOURCES = (
    Source("domains-local", "Domaines locaux", "local", "blocking", FR, STRUCTURED, "structured"),
    Source("domains-global", "Domaines Wikimédia", "global", "blocking", META, STRUCTURED, "structured"),
    Source("spam-local", "Anti-spam local", "local", "blocking", FR, "MediaWiki:Spam-blacklist", "regex"),
    Source("spam-global", "Anti-spam Wikimédia", "global", "blocking", META, "Spam blacklist", "regex"),
    Source("exceptions-local", "Exceptions locales", "local", "exception", FR, "MediaWiki:Spam-whitelist", "regex"),
    Source("ods", "Observatoire des sources", "fr", "editorial", FR, ODS, "ods"),
    Source("cite-unseen", "Cite Unseen (Wikipédia en anglais)", "en", "editorial", META, cite_unseen.SOURCE, "cite"),
    Source("noel-sans-ia-2026", "Noël sans IA (2026)", "fr", "editorial", FR, CAMPAIGN, "campaign"),
    Source("requests-local", "Demandes d’intervention locales", "fr", "watch", FR, "Discussion MediaWiki:Spam-blacklist", "revision"),
    Source("requests-global", "Demandes anti-spam sur Meta-Wiki", "global", "watch", META, "Talk:Spam blacklist", "revision"),
)


def snapshot_path():
    return Path(os.getenv("WIKIREPERE_SOURCES_FILE", ".cache/public-sources.json"))


def read_snapshot(path=None):
    try:
        data = json.loads((path or snapshot_path()).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def campaign_entries(html):
    entries = {}
    for link in BeautifulSoup(html, "html.parser").select("a[href]"):
        address = urlsplit(link["href"])
        day = CAMPAIGN_DAY.fullmatch(unquote(address.path))
        label = CAMPAIGN_LABEL.fullmatch(link.get_text(" ", strip=True))
        if address.netloc or not day or not label or day[1] != label[1]:
            continue
        if domain := domain_from(re.sub(r"\s*\.\s*", ".", label[2])):
            entries[domain] = {"name": domain, "domain": domain, "source": FR + address.path,
                               "date": f"2026-12-{int(day[1]):02d}"}
    if not entries:
        raise ValueError("Format du calendrier non reconnu")
    return entries


def regex_lines(content):
    for number, line in enumerate(content.splitlines(), 1):
        rule = line.split("#", 1)[0].strip()
        if rule and rule.lower() not in {"<pre>", "</pre>"}:
            yield number, rule


def domain_entries(content, revision, wiki):
    """Read an editorial list with one domain per line and optional # comments."""
    entries = {}
    for _, value in regex_lines(content):
        domain = domain_from(value)
        if not domain or not re.fullmatch(r"[a-z0-9.-]+", value, re.IGNORECASE):
            raise ValueError("Format attendu : un nom de domaine par ligne")
        entries[domain] = {"name": domain, "domain": domain, "source": source_url(wiki, revision)}
    return entries


def collect(source):
    """Return a version and comparable entries for one public list."""
    fmt = source.format
    if fmt == "campaign":
        page = cite_unseen.parse_page(source.wiki + "/w/api.php", page=source.title, prop="text|revid")
        entries = campaign_entries(page["text"])
        return page["revid"], list(entries), entries
    if fmt == "cite":
        snapshot = cite_unseen.fetch_snapshot()
        cite_unseen.save_snapshot(snapshot)
        return snapshot.revision, [repr(rule) for rule in snapshot.rules], None

    revision, code = source_page(source.wiki, source.title)
    if fmt == "revision":
        return revision, None, None
    if fmt == "ods":
        return revision, list(parse_ods(code, revision)), None
    if fmt == "structured":
        index, _, skipped, _ = parse_rules(source.wiki, STRUCTURED, revision, code)
        if skipped:
            raise ValueError("Entrées de domaine non reconnues")
        return revision, [domain for domain, entries in index.items() for _ in entries], None
    if fmt == "domain-lines":
        entries = domain_entries(code, revision, source.wiki)
        return revision, list(entries), entries
    if fmt == "regex":
        return revision, [rule for _, rule in regex_lines(code)], None
    raise ValueError(f"Format non pris en charge {fmt}")


def refresh(path=None):
    path = path or snapshot_path()
    previous = read_snapshot(path)
    checked_at = datetime.now(timezone.utc).isoformat()
    current = {}
    for source in SOURCES:
        old = previous.get(source.key, {})
        try:
            revision, entries, details = collect(source)
        except IO_ERRORS as error:
            current[source.key] = {**old, "checked_at": checked_at,
                                   "status": "stale" if old.get("verified_at") else "unavailable"}
            logger.warning("Liste %s indisponible (%s)", source.key, error)
            continue
        counts = None if entries is None else sorted({sha256(item.encode()).hexdigest() for item in entries})
        old_counts = old.get("fingerprints")
        added = set(counts) - set(old_counts) if counts is not None and old_counts is not None else None
        removed = set(old_counts) - set(counts) if added is not None else None
        history = old.get("history", [])
        if old.get("revision") != revision:
            history = [{"observed_at": checked_at, "revision": revision, "previous_revision": old.get("revision"),
                        "added": len(added) if added is not None else None,
                        "removed": len(removed) if removed is not None else None}, *history][:20]
        latest = {
            "checked_at": checked_at, "verified_at": checked_at, "status": "ok",
            "revision": revision, "total": len(entries) if entries is not None else None,
            "fingerprints": counts, "details": details,
            "added": len(added) if added is not None else None,
            "removed": len(removed) if removed is not None else None,
            "history": history,
        }
        current[source.key] = latest
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_json(path, current)
    return current


def catalog(snapshot=None):
    snapshot = read_snapshot() if snapshot is None else snapshot
    fields = ("checked_at", "verified_at", "status", "total", "added", "removed", "revision")
    rows = []
    for source in SOURCES:
        saved = snapshot.get(source.key, {})
        revision = saved.get("revision")
        anchor = cite_unseen.SECTION if source.format == "cite" else ""
        rows.append({
            "key": source.key, "label": source.label, "scope": source.scope, "kind": source.kind,
            "url": source.public_url(), "version_url": source_url(source.wiki, revision, anchor) if revision else None,
            **{field: saved.get(field) for field in fields},
            "history": saved.get("history", []),
            "publications": sorted((saved.get("details") or {}).values(), key=lambda entry: entry["date"], reverse=True)
            if source.format == "campaign" else [],
        })
    return {"frequency": "daily", "sources": rows}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    results = refresh()
    for key, result in results.items():
        logger.info("%s %s (%s)", key, result["status"], result.get("revision"))
    raise SystemExit(0 if any(result["status"] == "ok" for result in results.values()) else 1)
