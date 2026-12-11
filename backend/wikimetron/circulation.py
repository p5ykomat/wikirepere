"""Explore recurrences of a public excerpt or an exact external address."""

from datetime import datetime, timedelta, timezone
import re
from statistics import median
from urllib.parse import quote

import mwparserfromhell

from .discovery import API, PARAMS, WIKI, boundaries, diff_url, public_diff, recent_changes
from .editorial_models import compare_claims, lexical_pairs, literal_key, minilm_pairs
from .metrics.annulations_par_section import URL, added_passages, diff_rows
from .metrics.recurrences_entre_articles import address_key, current_mentions
from .transport import SourceError, request_json

API_ERRORS = (SourceError, KeyError, TypeError, ValueError)
LOOKBACK = (21, 14, 7, 0)
DIFFS_PER_SLOT = 3
MAX_INDEXED_PAGES = 4
MAX_LINK_REVISIONS = 3
MAX_CURRENT_PAGES = 12


def validate_subject(excerpt, link):
    if excerpt and not (8 <= len(excerpt.split()) and len(excerpt) <= 420):
        raise ValueError("Saisissez un extrait public de 8 mots minimum et de 420 caractères maximum.")
    if link:
        key = address_key(link)
        if not link.startswith(("https://", "http://")) or len(link) > 1024 or not key or key[1] is not None:
            raise ValueError("Saisissez une adresse Web complète commençant par https:// ou http://.")


def check_day(day, now):
    if not now.date() - timedelta(days=8) <= day < now.date():
        raise ValueError("Choisissez une journée UTC terminée parmi les huit derniers jours.")


def sampled_rows(day, now):
    collected = {}
    failed = 0
    for start, end in boundaries(day, day, now):
        try:
            rows = recent_changes(start, end)
        except API_ERRORS:
            failed += 1
            continue
        pages = set()
        for row in rows:
            if not row.get("old_revid") or not row.get("revid") or row["pageid"] in pages:
                continue
            pages.add(row["pageid"])
            collected[row["revid"]] = row
            if len(pages) >= DIFFS_PER_SLOT:
                break
    return collected, failed


def indexed_rows(day, pages, known):
    collected = {}
    failures = 0
    capped = 0
    for page in pages[:MAX_INDEXED_PAGES]:
        try:
            payload = request_json(API, params={**PARAMS, "action": "query", "prop": "revisions",
                                   "titles": page["title"], "rvprop": "ids|timestamp", "rvdir": "newer",
                                   "rvstart": f"{day}T00:00:00Z", "rvend": f"{day}T23:59:59Z",
                                   "rvlimit": MAX_LINK_REVISIONS})
            candidate = payload["query"]["pages"][0]
            for row in candidate.get("revisions", []):
                if row.get("parentid") and row["revid"] not in known:
                    collected[row["revid"]] = {**row, "old_revid": row["parentid"], "pageid": candidate["pageid"],
                                               "title": candidate["title"]}
            capped += int("continue" in payload)
        except API_ERRORS:
            failures += 1
    return collected, failures, capped


def measure_day(day, now, excerpt, link, indexed_pages):
    broad, failed = sampled_rows(day, now)
    targeted, failed_targeted, capped = indexed_rows(day, indexed_pages, broad)
    samples, link_events = [], []
    checked = 0
    link_key = address_key(link) if link else None
    for revid, row in {**broad, **targeted}.items():
        parent = row["old_revid"]
        event = {"revision": revid, "page_id": row["pageid"], "title": row["title"],
                 "date": row["timestamp"], "url": diff_url(revid, parent)}
        try:
            body = public_diff(revid, parent)
            passages = added_passages(body) if excerpt else []
            if link_key:
                added, removed = diff_rows(body)
                in_added = any(address_key(url) == link_key for url in URL.findall("\n".join(added)))
                in_removed = any(address_key(url) == link_key for url in URL.findall("\n".join(removed)))
                if in_added != in_removed:
                    link_events.append({**event, "direction": "added" if in_added else "removed"})
            checked += 1
        except API_ERRORS:
            continue
        for index, text in enumerate(passages[:2]):
            samples.append({**event, "id": f"{revid}.{index}", "text": text[:420], "literal_complete": len(text) <= 420})

    related = []
    method = None
    model_status = "not_applicable"
    if excerpt and samples:
        seed = {"id": "seed", "page_id": 0, "title": "Passage recherché", "text": excerpt}
        key = literal_key(excerpt)
        exact = [row for row in samples if row["literal_complete"] and literal_key(row["text"]) == key]
        related = [{**row, "relation": "exact"} for row in exact]
        options = [row for row in samples if row not in exact]
        if options:
            matrix = minilm_pairs([seed, *options], anchor_id="seed")
            method = "minilm" if matrix["status"] == "ok" else "lexical"
            candidates = matrix["items"] if method == "minilm" else lexical_pairs([seed, *options], anchor_id="seed")[:5]
            evaluation = compare_claims(candidates, method)
            model_status = evaluation["status"]
            related.extend({**pair["right"], "relation": pair["relation"]} for pair in evaluation["items"])

    return {"day": str(day), "checked": checked, "sampled": len(broad), "selected": len(broad) + len(targeted),
            "failed_slots": failed, "failed_targeted": failed_targeted, "capped_targeted": capped,
            "method": method, "model_status": model_status, "excerpt_events": sorted(related, key=lambda row: row["date"]),
            "link_events": sorted(link_events, key=lambda row: row["date"]),
            "excerpt_articles": len({row["page_id"] for row in related if row["relation"] in {"exact", "equivalent"}}),
            "link_articles": len({row["page_id"] for row in link_events if row["direction"] == "added"})}


def search_excerpt(excerpt):
    cleaned = re.sub(r"[^\w\s’'-]", " ", excerpt).strip()
    exact_query = '"' + " ".join(cleaned.split()[:24]) + '"'
    terms = [word for word in re.findall(r"[^\W\d_]+", cleaned.lower()) if len(word) >= 5]
    queries = [exact_query]
    if terms:
        queries.append(" ".join(sorted(set(terms), key=lambda word: (-len(word), word))[:4]))
    pages = {}
    status = "ok"
    for query in queries:
        try:
            data = request_json(API, params={**PARAMS, "action": "query", "list": "search",
                                "srsearch": query, "srnamespace": 0, "srlimit": MAX_CURRENT_PAGES})
            for row in data["query"]["search"]:
                pages[row["title"]] = {"title": row["title"]}
        except API_ERRORS:
            status = "partial"
    return list(pages.values()), status


def current_excerpt(excerpt, reports, indexed, status):
    candidates = {}
    for report in reversed(reports):
        for row in report["excerpt_events"]:
            if row["relation"] in {"exact", "equivalent"} and row["literal_complete"]:
                candidates.setdefault(row["title"], set()).add(row["text"])
    for article in indexed:
        candidates.setdefault(article["title"], set()).add(excerpt)
    if not candidates:
        return {"status": status, "pages": []}
    try:
        payload = request_json(API, params={**PARAMS, "action": "query", "prop": "revisions",
                               "titles": "|".join(list(candidates)[:MAX_CURRENT_PAGES]),
                               "rvprop": "ids|content", "rvslots": "main"})
        found = []
        for article in payload["query"]["pages"]:
            title = article["title"]
            revisions = article.get("revisions") or []
            row = revisions[0] if revisions else {}
            source = row.get("slots", {}).get("main", {}).get("content")
            if source is None or title not in candidates:
                status = "partial"
                continue
            text = literal_key(mwparserfromhell.parse(source).strip_code())
            for term in candidates[title]:
                if literal_key(term) in text:
                    found.append({"title": title, "url": f"{WIKI}/w/index.php?oldid={row['revid']}"})
                    break
        return {"status": "partial" if len(candidates) > MAX_CURRENT_PAGES else status, "pages": found}
    except API_ERRORS:
        return {"status": "unavailable", "pages": []}


def acceleration(reports, kind):
    key = f"{kind}_articles"
    values = [report[key] for report in reports]
    comparable = all(report["failed_slots"] == report["failed_targeted"] == report["capped_targeted"] == 0
                     and report["selected"] > 0 and report["checked"] == report["selected"] for report in reports)
    comparable &= len({report["sampled"] for report in reports}) == 1
    if kind == "excerpt":
        comparable &= all(report["model_status"] in {"ok", "not_applicable"} for report in reports)
        comparable &= len({report["method"] for report in reports if report["method"]}) <= 1
    baseline = median(values[:-1])
    return {"baseline": baseline if comparable else None,
            "increase": comparable and values[-1] >= 3 and values[-1] > max(values[:-1]),
            "comparable": comparable}


def track(day, excerpt, link, progress, *, now=None):
    now = now or datetime.now(timezone.utc)
    check_day(day, now)
    validate_subject(excerpt, link)
    if not excerpt and not link:
        raise ValueError("Indiquez un extrait ou une adresse à suivre.")
    link_index = current_mentions(WIKI, None, [link], max_requests=4)[0] if link else None
    excerpt_index, excerpt_status = search_excerpt(excerpt) if excerpt else ([], None)
    link_pages = link_index["pages"] if link_index else []
    if link and excerpt:
        indexed = excerpt_index[:2] + link_pages[:2]
    else:
        indexed = excerpt_index or link_pages
    indexed = list({page["title"]: page for page in indexed}.values())
    stages = {"collection": {"done": 0, "total": len(LOOKBACK)}, "comparison": {"done": 0, "total": 1}}
    progress(stages)
    days = []
    for offset in LOOKBACK:
        days.append(measure_day(day - timedelta(days=offset), now, excerpt, link, indexed))
        stages["collection"]["done"] += 1
        progress(stages)
    visible = current_excerpt(excerpt, days, excerpt_index, excerpt_status) if excerpt else None
    signals = {kind: acceleration(days, kind) for kind, value in (("excerpt", excerpt), ("link", link)) if value}
    stages["comparison"]["done"] = 1
    progress(stages)
    return {"mode": "tracking", "excerpt": excerpt, "link": link, "days": days, "signals": signals,
            "current_excerpt": visible, "current_link": link_index, "observed_until": now.isoformat()}
