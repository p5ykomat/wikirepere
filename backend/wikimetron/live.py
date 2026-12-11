"""Short-lived editorial signals for public recent changes on French Wikipedia."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
import logging
import os
from pathlib import Path
import re
from time import monotonic, sleep, time

import requests

from .discovery import API, PARAMS, WIKI, public_diff
from .editorial_models import atomic_json, literal_key, qwen
from .metrics.annulations_par_section import URL, added_passages, diff_rows
from .metrics.domaines_bloques import blocked_matches, blocked_sources
from .metrics.recurrences_entre_articles import address_key
from .transport import SourceError, USER_AGENT, request_json

STREAM = "https://stream.wikimedia.org/v2/stream/recentchange"
WINDOW = 3600
MAX_ROWS = 6000
DIFF_INTERVAL = 8
logger = logging.getLogger(__name__)
REF = re.compile(r"<ref\b", re.I)
NUMBER = re.compile(r"\b\d+(?:[,. ]\d+)?%?\b")
ERRORS = (SourceError, KeyError, TypeError, ValueError)


def feed_path():
    return Path(os.getenv("WIKIREPERE_LIVE_FILE", ".cache/live/feed.json"))


def snapshot():
    try:
        return json.loads(feed_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"updated": None, "rows": []}


def eligible(event):
    revision = event.get("revision") or {}
    if (event.get("wiki") != "frwiki" or event.get("namespace") != 0 or event.get("bot") is not False
            or event.get("type") not in {"edit", "new"} or not isinstance(event.get("timestamp"), int)
            or not isinstance(revision.get("new"), int) or revision["new"] <= 0):
        return None
    title = event.get("title")
    if not isinstance(title, str) or not title:
        return None
    lengths = event.get("length") or {}
    old, new = lengths.get("old"), lengths.get("new")
    delta = new - old if isinstance(old, int) and isinstance(new, int) else None
    return {"id": revision["new"], "parent": revision.get("old") or 0, "title": title,
            "type": event["type"], "timestamp": event["timestamp"], "delta": delta,
            "status": "metadata", "signals": []}


def excerpt_changes(row):
    if row["parent"]:
        body = public_diff(row["id"], row["parent"])
        added, removed = diff_rows(body)
        return added_passages(body), "\n".join(added), "\n".join(removed)
    data = request_json(API, params={**PARAMS, "action": "query", "prop": "revisions", "revids": row["id"],
                        "rvprop": "ids|content", "rvslots": "main"})
    raw = data["query"]["pages"][0]["revisions"][0]["slots"]["main"]["content"]
    if not isinstance(raw, str):
        raise ValueError("unavailable revision")
    return [], raw, ""


def fingerprints(passages, links):
    return [sha256(value.encode()).hexdigest() for value in [
        *(literal_key(passage) for passage in passages if len(passage) <= 420),
        *(repr(key) for key in sorted(links, key=repr)),
    ]]


def inspect(row):
    try:
        passages, added, removed = excerpt_changes(row)
    except ERRORS:
        return {**row, "status": "unavailable"}
    signals = []
    added_links = set(filter(None, (address_key(url) for url in URL.findall(added))))
    removed_links = set(filter(None, (address_key(url) for url in URL.findall(removed))))
    new_links = added_links - removed_links
    if len(REF.findall(removed)) > len(REF.findall(added)):
        signals.append("reference_removed")
    if passages and not REF.search(added) and not new_links and sum(len(text.split()) for text in passages) >= 20:
        signals.append("uncited_addition")
    if NUMBER.findall(added) and NUMBER.findall(removed) and Counter(NUMBER.findall(added)) != Counter(NUMBER.findall(removed)):
        signals.append("number_changed")
    if row["type"] == "new" and not REF.search(added) and not added_links:
        signals.append("new_without_reference")
    if new_links:
        lists = blocked_sources(WIKI)
        if any(blocked_matches(host, path, lists) for host, _, path, _ in new_links):
            signals.append("listed_link")
    return {**row, "status": "reviewed", "signals": signals, "fingerprints": fingerprints(passages, new_links)}


def recommend(row, rows):
    keys = set(row.get("fingerprints", []))
    related = [{"id": other["id"], "title": other["title"]} for other in rows.values()
               if keys and other["title"] != row["title"] and keys.intersection(other.get("fingerprints", []))]
    if related:
        row["signals"] = [*row["signals"], "repeated_elsewhere"]
        row["related"] = list({item["title"]: item for item in related}.values())[:5]
    return row


def public_feed(now=None):
    now = now if now is not None else time()
    feed = snapshot()
    rows = sorted((row for row in feed["rows"] if row["timestamp"] >= now - WINDOW),
                  key=lambda row: row["timestamp"], reverse=True)
    recent = rows[:80]
    selected = [row for row in rows if row["signals"]]
    table = Counter((row["timestamp"] // 300 * 300, row["type"], signal) for row in rows for signal in row["signals"])
    return {"status": "live" if feed["updated"] and now - feed["updated"] < 65 else "unavailable",
            "updated": feed["updated"], "observed_since": feed.get("observed_since"), "observed": len(rows),
            "read": sum(row["status"] == "reviewed" for row in rows),
            "unavailable": sum(row["status"] == "unavailable" for row in rows),
            "heatmap": [{"start": start, "type": kind, "signal": signal, "count": count}
                        for (start, kind, signal), count in sorted(table.items())],
            "rows": [{key: value for key, value in row.items() if key != "fingerprints"}
                     for row in sorted({row["id"]: row for row in recent + selected}.values(),
                                       key=lambda row: row["timestamp"], reverse=True)]}


def explain(row):
    _, added, removed = excerpt_changes(row)
    # Give the model observations from the public revision pair, rather than external pages.
    evidence = {"avant": removed[:1800], "apres": added[:1800]}
    if not any(evidence.values()):
        raise ValueError("empty evidence")
    output = qwen(
        'Identifie brièvement un fait précis qui a changé dans ces lignes, puis propose une question à vérifier dans une source. '
        'Retourne {"change":"phrase", "question":"phrase", "preuve":"citation exacte tirée de avant ou apres"}. '
        'Si aucun changement factuel clair, utilise des chaînes vides. Ne porte aucun jugement sur les personnes.',
        evidence,
    )
    statement, question, quote = (output[key] for key in ("change", "question", "preuve"))
    if not all(isinstance(value, str) and len(value) <= 420 for value in (statement, question, quote)):
        raise ValueError("invalid review")
    if not quote or not any(quote in value for value in evidence.values()):
        return {"status": "insufficient"}
    return {"status": "ok", "change": statement, "question": question, "quote": quote,
            "side": "avant" if quote in evidence["avant"] else "après", "model": "Qwen sur Lift Wing"}


def sse_events(lines):
    data = []
    for line in lines:
        if line.startswith("data:"):
            data.append(line[5:].lstrip())
        if not line:
            if data:
                try:
                    yield json.loads("\n".join(data))
                except ValueError:
                    pass
                data.clear()
        elif line.startswith(":"):
            yield None


def main():
    import fcntl

    path = feed_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.with_suffix(".lock").open("a") as lock, ThreadPoolExecutor(max_workers=1) as pool:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        previous = snapshot()
        rows = {row["id"]: row for row in previous["rows"]}
        observed_since = (previous.get("observed_since") or int(time())) if previous["updated"] and time() - previous["updated"] < 120 else int(time())
        pending = None
        last_inspection = last_write = 0
        while True:
            try:
                with requests.get(STREAM, params={"since": datetime.fromtimestamp(max(observed_since, time() - 90),
                                  timezone.utc).isoformat()}, headers={"User-Agent": USER_AGENT, "Accept": "text/event-stream"},
                                  stream=True, timeout=(5, 50)) as response:
                    response.raise_for_status()
                    for event in sse_events(line.decode("utf-8", "replace") for line in response.iter_lines(chunk_size=256)):
                        if event and (row := eligible(event)) and row["id"] not in rows:
                            rows[row["id"]] = row
                            if (pending is None and monotonic() - last_inspection >= DIFF_INTERVAL
                                    and (row["type"] == "new" or abs(row["delta"] or 0) >= 40)):
                                pending = pool.submit(inspect, row)
                                last_inspection = monotonic()
                        if pending is not None and pending.done():
                            result = pending.result()
                            rows[result["id"]] = recommend(result, rows)
                            pending = None
                        if monotonic() - last_write >= 5:
                            now = time()
                            kept = sorted((row for row in rows.values() if row["timestamp"] >= now - WINDOW),
                                          key=lambda row: row["timestamp"], reverse=True)[:MAX_ROWS]
                            rows = {row["id"]: row for row in kept}
                            atomic_json(path, {"updated": now, "observed_since": observed_since, "rows": kept})
                            last_write = monotonic()
            except (requests.RequestException, OSError):
                logger.warning("Flux EventStreams interrompu, reconnexion dans 15 secondes.")
            sleep(15)


if __name__ == "__main__":
    main()
