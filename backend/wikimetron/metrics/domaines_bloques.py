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
def load_rules(wiki, title, cache_day):
    revision, content = source_page(wiki, title)
    index = {}
    patterns = []
    skipped = 0
    evidence = source_url(wiki, revision)
    if title == STRUCTURED:
        entries = json.loads(content)
        if not isinstance(entries, list):
            raise ValueError("Format des domaines bloqués non reconnu")
        for entry in entries:
            value = domain_from(entry["domain"])
            if value:
                index.setdefault(value, []).append({"rule": value, "source": evidence})
            else:
                skipped += 1
    else:
        for line in content.splitlines():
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
            if match[2]:
                patterns.append((domain, match[2].replace(r"\.", "."),
                                 {"rule": rule, "source": evidence}))
            else:
                index.setdefault(domain, []).append({"rule": rule, "source": evidence})
    return index, patterns, skipped, evidence


def blocked_sources(wiki):
    definitions = [(wiki, STRUCTURED, "Domaines locaux"),
                   (META, STRUCTURED, "Domaines Wikimédia"),
                   (wiki, "MediaWiki:Spam-blacklist", "Anti-spam local"),
                   (META, "Spam blacklist", "Anti-spam Wikimédia")]
    result = []
    for site, title, label in definitions:
        try:
            index, paths, skipped, evidence = load_rules(site, title, int(time() // 86400))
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
