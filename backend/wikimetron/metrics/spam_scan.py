"""Check public article links via MediaWiki and attribute matches to public rules."""

from collections import defaultdict
from functools import lru_cache
import re
from time import time
from urllib.parse import urlencode

from bs4 import BeautifulSoup
import pcre2

from ..public_sources import IO_ERRORS, SOURCES, read_snapshot, regex_lines
from ..transport import request_json
from . import cite_unseen
from .cite_unseen import http_url, parse_page
from .domaines_bloques import META, STRUCTURED, blocked_matches, parse_rules, rule_coverage
from .recurrences_entre_articles import address_key
from .sources_discutees import discussed_sources, matching_domains, source_page, source_url

MAX_LINKS = 1500
MAX_REQUESTS = 75
PREFIX = rb"(*LIMIT_MATCH=100000)(*LIMIT_DEPTH=500)(*LIMIT_HEAP=512)(?:https?:)?//+[a-z0-9_.-]*("
LITERAL_START = re.compile(rb"^\\b([a-z0-9-]{3,})(?=\\\.|\\b|/)", re.IGNORECASE)


def article_links(html):
    links = defaultdict(dict)
    section = "Introduction"
    section_anchor = ""
    soup = BeautifulSoup(html, "html.parser")
    for element in soup.find_all(["h2", "h3", "h4", "h5", "h6", "a"]):
        if element.name != "a":
            section = element.get_text(" ", strip=True)
            heading = element.select_one(".mw-headline[id]")
            section_anchor = element.get("id") or (heading["id"] if heading else "")
            continue
        if not (raw := element.get("href")):
            continue
        note = element.find_parent("li", id=re.compile(r"^cite_note-"))
        if note is None and "external" not in element.get("class", []) and "mw:ExtLink" not in element.get("rel", []):
            continue
        parsed = http_url(raw)
        if not parsed:
            continue
        label = note["id"] if note else section
        position = {"label": label.removeprefix("cite_note-") if note else label, "note": bool(note)}
        position["anchor"] = note["id"] if note else section_anchor
        links[parsed.geturl()][(bool(note), label)] = position
    return links


@lru_cache(maxsize=12)
def compile_list(content):
    patterns = []
    skipped = {}
    for line, rule in regex_lines(content):
        if rule.endswith("\\"):
            skipped[line] = "invalid"
            continue
        fragment = re.sub(r"\\*/", "/", rule).encode("utf-8")
        try:
            # MediaWiki wraps each rule in a URL prefix, preserving the capture group.
            regex = pcre2.compile(PREFIX + fragment + b")", pcre2.IGNORECASE | pcre2.MULTILINE, jit=False)
        except pcre2.LibraryError:
            skipped[line] = "invalid"
            continue
        literal = LITERAL_START.match(fragment) if b"|" not in fragment else None
        patterns.append((line, rule, regex, literal[1].lower() if literal else None))
    return tuple(patterns), skipped


def official_status(api, links):
    results = dict.fromkeys(links, "unavailable")
    requests_left = MAX_REQUESTS

    def check(batch):
        nonlocal requests_left
        if requests_left <= 0:
            return
        requests_left -= 1
        try:
            result = request_json(api, params={
                "action": "spamblacklist", "format": "json", "formatversion": 2, "maxlag": 5,
                "url": "\x1f" + "\x1f".join(batch),
            }, attempts=1)["spamblacklist"]["result"]
        except IO_ERRORS:
            return
        if result == "ok":
            results.update(dict.fromkeys(batch, "clear"))
        elif result == "blacklisted" and len(batch) == 1:
            results[batch[0]] = "blocked"
        elif result == "blacklisted":
            midpoint = len(batch) // 2
            check(batch[:midpoint])
            check(batch[midpoint:])

    batch = []
    for link in links:
        if len(batch) == 50 or len(urlencode({"url": "\x1f".join([*batch, link])})) > 6500:
            if batch:
                check(batch)
                batch = []
        batch.append(link)
    if batch:
        check(batch)
    return results


def attribute(links, wiki):
    matches = {url: {"rules": [], "exceptions": []} for url in links}
    targets = [(link, link.replace("．", ".").encode("utf-8")) for link in links]
    inputs = [(link, target, target.lower()) for link, target in targets]
    coverage = []
    for definition in (item for item in SOURCES if item.format == "regex"):
        site = wiki if definition.scope == "local" else definition.wiki
        title, label = definition.title, definition.label
        try:
            revision, content = source_page(site, title)
        except IO_ERRORS:
            coverage.append({"label": label, "source": definition.public_url(wiki), "status": "unavailable"})
            continue
        source = source_url(site, revision)
        patterns, errors = compile_list(content)
        regex_errors = set()
        matched = set()
        exception = definition.kind == "exception"
        for line, rule, regex, literal in patterns:
            for url, target, folded in inputs:
                if literal is not None and literal not in folded:
                    continue
                try:
                    found = regex.search(target)
                except pcre2.LibraryError:
                    regex_errors.add(line)
                    continue
                if found:
                    matches[url]["exceptions" if exception else "rules"].append({
                        "list": label, "line": line, "rule": rule, "source": source,
                    })
                    matched.add(line)
        skipped = len(errors) + len(regex_errors)
        coverage.append({"label": label, "source": source, "status": "partial" if skipped else "ok",
                         "total": len(patterns) + len(errors), "checked": len(patterns) - len(regex_errors),
                         "skipped": skipped, "matched": len(matched), "invalid": len(errors),
                         "limited": len(regex_errors)})
    return matches, coverage


def structured_matches(links, wiki):
    lists = []
    for definition in (item for item in SOURCES if item.format == "structured"):
        site = wiki if definition.scope == "local" else definition.wiki
        try:
            revision, content = source_page(site, definition.title)
            lists.append((definition.label, *parse_rules(site, STRUCTURED, revision, content)))
        except IO_ERRORS:
            lists.append((definition.label, None, [], 0, definition.public_url(wiki)))
    addresses = {url: (key[0], key[2]) for url in links if (key := address_key(url))}
    return {url: blocked_matches(*address, lists) for url, address in addresses.items()}, rule_coverage(
        lists, set(addresses.values())
    )


def editorial_matches(links, lang):
    results = {url: [] for url in links}
    hosts = {url: key[0] for url in links if (key := address_key(url))}
    daily = read_snapshot()
    coverage = []
    for definition in (item for item in SOURCES if item.kind == "editorial"):
        if definition.scope == "fr" and lang != "fr":
            continue
        status = "ok"
        evidence = definition.public_url()
        found = {}
        total = None
        try:
            if definition.format == "ods":
                index, evidence = discussed_sources()
                total = len(index)
                found = {url: matching_domains(domain, index) for url, domain in hosts.items()}
            elif definition.format in {"campaign", "domain-lines"}:
                saved = daily.get(definition.key, {})
                status = saved.get("status", "unavailable")
                if saved.get("revision"):
                    evidence = source_url(definition.wiki, saved["revision"])
                index = {domain: [entry] for domain, entry in (saved.get("details") or {}).items()}
                total = len(index) if status != "unavailable" else None
                found = {url: matching_domains(domain, index) for url, domain in hosts.items()}
            elif definition.format == "cite":
                snapshot = cite_unseen.get_snapshot()
                status = "unavailable"
                if snapshot:
                    status = "stale" if time() - snapshot.fetched_at > cite_unseen.DAY else "ok"
                    evidence = source_url(META, snapshot.revision, cite_unseen.SECTION)
                    total = len(snapshot.rules)
                    for url in hosts:
                        matched = [rule.domain or rule.url_string for rule in snapshot.rules if rule.matches(http_url(url))]
                        found[url] = [{"name": rule, "source": evidence} for rule in dict.fromkeys(matched)]
            else:
                raise ValueError(f"Format non pris en charge {definition.format}")
        except IO_ERRORS:
            status, total, found = "unavailable", None, {}
        for url, notices in found.items():
            results[url].extend({**notice, "list": definition.label} for notice in notices)
        coverage.append({"label": definition.label, "source": evidence, "status": status, "total": total,
                         "matched_links": sum(bool(notices) for notices in found.values()) if total is not None else None})
    return results, coverage


def scan_article(lang, revision):
    wiki = f"https://{lang}.wikipedia.org"
    api = f"{wiki}/w/api.php"
    page = parse_page(api, oldid=revision, prop="text|revid")
    links = article_links(page["text"])
    selected = [url for url in links if len(url) <= 2048 and not any(ord(char) < 32 for char in url)][:MAX_LINKS]
    matches, coverage = attribute(selected, wiki)
    domains, domain_coverage = structured_matches(selected, wiki)
    official = official_status(api, selected)
    context, context_coverage = editorial_matches(selected, lang)
    rows = [{"url": url, "official": official[url], "positions": list(links[url].values()), **matches[url],
             "domains": domains.get(url, []), "context": context[url]}
            for url in selected]
    return {
        "article_url": f"{wiki}/w/index.php?oldid={revision}", "title": page.get("title"), "revision": revision,
        "total_links": len(links), "attempted_links": len(selected),
        "checked_links": sum(status != "unavailable" for status in official.values()),
        "blocked_links": sum(status == "blocked" for status in official.values()),
        "rows": rows, "coverage": domain_coverage + coverage, "editorial_coverage": context_coverage,
    }
