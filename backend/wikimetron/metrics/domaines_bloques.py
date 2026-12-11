"""Match current public domain and anti-spam rules with explicit coverage."""

from functools import lru_cache
import json
import re
from time import time

from ..transport import SourceError
from .sources_discutees import domain_from, matching_domains, source_page, source_url

META = "https://meta.wikimedia.org"
STRUCTURED = "MediaWiki:BlockedExternalDomains.json"


@lru_cache(maxsize=16)
def parse_rules(wiki, title, revision, content):
    index = {}
    patterns = []
    skipped = 0
    evidence = source_url(wiki, revision)
    if title == STRUCTURED:
        entries = json.loads(content)
        if not isinstance(entries, list):
            raise ValueError("Format des domaines bloqués non reconnu")
        for rule_id, entry in enumerate(entries, 1):
            domain = entry.get("domain") if isinstance(entry, dict) else None
            value = domain_from(domain) if isinstance(domain, str) else None
            if value:
                index.setdefault(value, []).append({"rule": value, "source": evidence, "rule_id": rule_id})
            else:
                skipped += 1
    else:
        for rule_id, line in enumerate(content.splitlines(), 1):
            rule = line.split("#", 1)[0].strip()
            if not rule or rule in {"<pre>", "</pre>"}:
                continue
            # Restrict the Python subset to simple anchored domains and optional literal paths.
            literal = rule.removeprefix(r"\b")
            if literal == rule:
                skipped += 1
                continue
            literal = literal.removesuffix(r"\b") if "/" not in literal else literal
            literal = literal.replace(r"\/", "/").removesuffix(".*")
            match = re.fullmatch(r"((?:[\w-]+\\\.)+[\w-]+)(/(?:[\w/.-]|\\\.)+)?", literal)
            if not match:
                skipped += 1
                continue
            domain = match[1].replace(r"\.", ".").lower()
            entry = {"rule": rule, "source": evidence, "rule_id": rule_id}
            if match[2]:
                patterns.append((domain, match[2].replace(r"\.", "."), entry))
            else:
                index.setdefault(domain, []).append(entry)
    return index, patterns, skipped, evidence


@lru_cache(maxsize=32)
def recent_source_page(wiki, title, minute):
    return source_page(wiki, title)


def load_rules(wiki, title, minute=None):
    revision, content = (
        source_page(wiki, title) if minute is None else recent_source_page(wiki, title, minute)
    )
    return parse_rules(wiki, title, revision, content)


def blocked_sources(wiki):
    definitions = [(wiki, STRUCTURED, "Domaines locaux"),
                   (META, STRUCTURED, "Domaines Wikimédia"),
                   (wiki, "MediaWiki:Spam-blacklist", "Anti-spam local"),
                   (META, "Spam blacklist", "Anti-spam Wikimédia")]
    result = []
    for site, title, label in definitions:
        try:
            index, paths, skipped, evidence = load_rules(site, title, int(time() // 60))
            result.append((label, index, paths, skipped, evidence))
        except (SourceError, KeyError, TypeError, IndexError, ValueError):
            result.append((label, None, [], 0, None))
    return result


def blocked_matches(domain, path, lists):
    matches = []
    for label, index, paths, _, _ in lists:
        if index is None:
            continue
        hits = matching_domains(domain, index)
        hits.extend(item for name, prefix, item in paths
                    if (domain == name or domain.endswith("." + name)) and path.startswith(prefix))
        matches.extend({**hit, "list": label} for hit in hits)
    return matches


def rule_coverage(lists, addresses):
    matched = set()
    for domain, path in addresses:
        matched.update((hit["list"], hit["rule_id"]) for hit in blocked_matches(domain, path, lists))
    counts = {}
    for label, _ in matched:
        counts[label] = counts.get(label, 0) + 1
    result = []
    for label, index, paths, skipped, url in lists:
        checked = sum(map(len, index.values())) + len(paths) if index is not None else None
        result.append({
            "label": label, "source": url, "status": "unavailable" if checked is None else "partial" if skipped else "ok",
            "total": checked + skipped if checked is not None else None, "checked": checked,
            "skipped": skipped if checked is not None else None, "matched": counts.get(label, 0) if checked is not None else None,
        })
    return result
