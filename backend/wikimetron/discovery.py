"""Explore sampled public reverted additions across French Wikipedia."""

from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from .editorial_models import compare_claims, exact_pairs, lexical_pairs, minilm_pairs
from .metrics.annulations_par_section import added_passages
from .transport import SourceError, request_json

WIKI = "https://fr.wikipedia.org"
API = f"{WIKI}/w/api.php"
PARAMS = {"format": "json", "formatversion": 2, "maxlag": 5}
REVERT_ACTIONS = {"mw-undo", "mw-rollback", "mw-manual-revert"}
SLOT_HOURS = 6
SCAN_PER_SLOT = 40
DIFFS_PER_SLOT = 2
MAX_EXACT_PAIRS = 12


def boundaries(first, last, now):
    day = first
    while day <= last:
        for hour in range(0, 24, SLOT_HOURS):
            start = datetime(day.year, day.month, day.day, hour, tzinfo=timezone.utc)
            end = min(start + timedelta(hours=SLOT_HOURS, seconds=-1), now)
            if start <= end:
                yield start, end
        day += timedelta(days=1)


def check_period(first, last, today):
    if not today - timedelta(days=29) <= first <= last <= today or (last - first).days >= 7:
        raise ValueError("Choisissez de 1 à 7 jours dans les 30 derniers jours UTC.")


def recent_changes(start, end, *, reverted=False, limit=SCAN_PER_SLOT):
    data = request_json(API, params={**PARAMS, "action": "query", "list": "recentchanges",
                        "rcdir": "newer", "rcstart": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "rcend": end.strftime("%Y-%m-%dT%H:%M:%SZ"), "rcnamespace": 0, "rctype": "edit|new",
                        **({"rctag": "mw-reverted"} if reverted else {}),
                        "rcprop": "title|ids|timestamp|tags", "rclimit": limit})
    return data["query"]["recentchanges"]


def public_diff(revid, parent):
    data = request_json(API, params={**PARAMS, "action": "compare", "fromrev": parent,
                        "torev": revid, "prop": "diff"})
    return data["compare"]["body"]


def diff_url(revid, parent):
    return f"{WIKI}/w/index.php?{urlencode({'diff': revid, 'oldid': parent})}"


def discover(first, last, progress, *, now=None):
    now = now or datetime.now(timezone.utc)
    check_period(first, last, now.date())
    slots = list(boundaries(first, last, now))
    samples = []
    seen_revisions = set()
    seen_pages = set()
    selected = 0
    read = 0
    failed_slots = 0
    stages = {"collection": {"done": 0, "total": len(slots)}, "comparison": {"done": 0, "total": 1}}
    progress(stages)

    for i, (start, end) in enumerate(slots, 1):
        try:
            rows = recent_changes(start, end, reverted=True)
        except (SourceError, KeyError, TypeError, ValueError):
            rows = []
            failed_slots += 1
        slot_pages = set()
        for row in sorted(rows, key=lambda row: row["pageid"] in seen_pages):
            revid, parent, page_id = row.get("revid"), row.get("old_revid"), row.get("pageid")
            if (not all(type(n) is int and n > 0 for n in (revid, parent, page_id))
                    or page_id in slot_pages or revid in seen_revisions
                    or REVERT_ACTIONS.intersection(row.get("tags", []))):
                continue
            seen_revisions.add(revid)
            seen_pages.add(page_id)
            slot_pages.add(page_id)
            selected += 1
            try:
                passages = added_passages(public_diff(revid, parent))
                read += 1
            except (SourceError, KeyError, TypeError, ValueError):
                passages = []
            if passages:
                text = passages[0]
                samples.append({"id": revid, "page_id": page_id, "title": row["title"], "revision": revid,
                                "date": row["timestamp"], "text": text[:420], "literal_complete": len(text) <= 420,
                                "url": diff_url(revid, parent)})
            if len(slot_pages) >= DIFFS_PER_SLOT:
                break
        stages["collection"]["done"] = i
        progress(stages)

    exact = exact_pairs(samples)
    semantic = minilm_pairs(samples)
    method = "minilm" if semantic["status"] == "ok" else "lexical"
    candidates = semantic["items"] if method == "minilm" else lexical_pairs(samples)[:5]
    claims = compare_claims(candidates, method)
    stages["comparison"]["done"] = 1
    progress(stages)
    return {
        "period": {"start": str(first), "end": str(last), "timezone": "UTC"},
        "observed_until": now.isoformat(),
        "coverage": {"windows": len(slots), "failed_windows": failed_slots, "selected_diffs": selected, "read_diffs": read},
        "passages": len(samples), "articles_with_passages": len({item["page_id"] for item in samples}),
        "exact": exact[:MAX_EXACT_PAIRS], "exact_count": len(exact), "claims": claims, "semantic_status": semantic["status"],
    }
