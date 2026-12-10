"""Descriptive article analysis using one paginated history per observation."""

from collections import Counter
from datetime import date, datetime, timedelta, timezone
import ipaddress
import re
from urllib.parse import quote

from .metrics.attention import analyze_attention
from .metrics.discussion import summarize_discussion
from .metrics.rythme_editorial import editorial_rhythm
from .transport import SourceError, request_json

MODEL = "outlink-topic-model"
TOPIC_ENDPOINT = f"https://api.wikimedia.org/service/lw/inference/v1/models/{MODEL}:predict"
REVERT_ACTIONS = {"mw-undo", "mw-rollback", "mw-manual-revert"}
SCHEMA = "wikirepere.article.v1"
MAX_HISTORY_REQUESTS = 24


def action(lang, **params):
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", lang):
        raise ValueError("Édition linguistique invalide")
    return request_json(
        f"https://{lang}.wikipedia.org/w/api.php",
        params=dict(action="query", format="json", formatversion=2, maxlag=5, **params),
    )


def paginated(lang, params, extract, limit=MAX_HISTORY_REQUESTS):
    rows = []
    continuation = {}
    seen = set()
    for _ in range(limit):
        try:
            page = action(lang, **params, **continuation)
            items = extract(page)
            if not isinstance(items, list):
                raise TypeError("expected list")
        except (SourceError, KeyError, TypeError) as error:
            return rows, "partial" if rows else "unavailable", getattr(error, "status", None)
        rows.extend(items)
        continuation = page.get("continue")
        if not continuation:
            return rows, "ok", None
        token = tuple(sorted(continuation.items()))
        if token in seen:
            break
        seen.add(token)
    return rows, "partial", None


def day_range(start, end):
    return [(start + timedelta(days=index)).isoformat() for index in range((end - start).days + 1)]


def metric(value, status="ok", denominator=None, error=None):
    return {"value": value, "status": status, "denominator": denominator, "http_status": error}


def metadata(title, lang):
    data = action(
        lang, titles=title, redirects=1, prop="info|pageprops|revisions",
        ppprop="disambiguation|wikibase_item", inprop="protection|url|talkid", rvlimit=1, rvprop="ids|timestamp",
    )
    page, = data["query"]["pages"]
    if "missing" in page or "invalid" in page or page.get("ns") != 0:
        raise ValueError("Article Wikipédia introuvable")
    return page


def current_badges(page, lang):
    item = page.get("pageprops", {}).get("wikibase_item")
    site = lang.replace("-", "_") + "wiki"
    if not item:
        return {"status": "not_applicable", "badges": []}
    try:
        payload = request_json(
            "https://www.wikidata.org/w/api.php",
            params=dict(action="wbgetentities", format="json", ids=item, props="sitelinks",
                        sitefilter=site, maxlag=5),
        )
        badges = payload["entities"][item]["sitelinks"][site]["badges"]
    except (SourceError, KeyError, TypeError):
        return {"status": "unavailable", "badges": []}
    return {"status": "ok", "wikidata_item": item, "badges": [
        badge for badge in badges if badge in {"Q17437796", "Q17437798"}
    ]}


def revisions(page, lang, start, end):
    return paginated(
        lang,
        dict(pageids=page["pageid"], prop="revisions", rvprop="ids|timestamp|user|userid|tags",
             rvlimit="max", rvdir="newer", rvstart=f"{start}T00:00:00Z", rvend=f"{end}T23:59:59Z"),
        lambda data: data["query"]["pages"][0].get("revisions", []),
    )


def views(title, lang, start, end):
    label = quote(title.replace(" ", "_"), safe="")
    window = f"{start:%Y%m%d}00/{end:%Y%m%d}00"
    url = f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/{lang}.wikipedia/all-access/user/{label}/daily/{window}"
    try:
        payload = request_json(url, missing_is_empty=True)
        if payload is None:
            return {}, "unavailable", 404
        values = {datetime.strptime(row["timestamp"][:8], "%Y%m%d").date().isoformat(): row["views"]
                  for row in payload["items"]}
        if any(not isinstance(value, int) or value < 0 for value in values.values()):
            raise ValueError("invalid view count")
    except (SourceError, KeyError, TypeError, ValueError) as error:
        return {}, "unavailable", getattr(error, "status", None)
    if not values:
        return values, "unavailable", None
    status = "ok" if set(day_range(start, end)).issubset(values) else "partial"
    return values, status, None


def protection_events(title, lang, start, end):
    rows, status, error = paginated(
        lang,
        dict(list="logevents", letype="protect", letitle=title, leprop="ids|type|timestamp",
             lelimit="max", ledir="newer", lestart=f"{start}T00:00:00Z", leend=f"{end}T23:59:59Z"),
        lambda data: data["query"]["logevents"],
    )
    events = [{"id": row["logid"], "date": row["timestamp"][:10], "action": row["action"]}
              for row in rows if row.get("action") in {"protect", "unprotect", "modify", "move_prot"}]
    if len(events) != len(rows) and status == "ok":
        status = "partial"
    return events, status, error


def talk_activity(page, lang, start, end):
    talkid = page.get("talkid")
    if not talkid:
        return {"status": "not_applicable", "threads": []}
    title = ""
    def extract(data):
        nonlocal title
        talk = data["query"]["pages"][0]
        if "missing" in talk or talk.get("ns") != 1:
            raise KeyError("talk page")
        title = talk["title"]
        return talk.get("revisions", [])
    rows, status, _ = paginated(
        lang, dict(pageids=talkid, prop="revisions", rvprop="ids|comment", rvlimit="max",
                   rvstart=f"{end}T23:59:59Z", rvend=f"{start}T00:00:00Z"),
        extract, limit=2,
    )
    return summarize_discussion(rows, status, title, f"https://{lang}.wikipedia.org")


def editor_class(row):
    name = row.get("user")
    if not name or "userhidden" in row:
        return "hidden"
    if "temp" in row or re.fullmatch(r"~\d{4}-[\d-]+", name):
        return "temporary"
    try:
        ipaddress.ip_address(name)
        return "ip"
    except ValueError:
        return "registered" if row.get("userid", 0) > 0 else "hidden"


def active_blocks(names, lang):
    users = list(names)
    blocked = {}
    for start in range(0, len(users), 50):
        group = users[start:start + 50]
        rows, status, error = paginated(
            lang, dict(list="blocks", bkusers="|".join(group), bkprop="user|expiry|flags|restrictions",
                       bklimit="max"),
            lambda data: data["query"]["blocks"],
        )
        if status != "ok":
            return None, status, error
        for row in rows:
            if row.get("user") in names:
                blocked.setdefault(row["user"], []).append(row)
    return blocked, "ok", None


def historical_blocks(authors, lang, end):
    """Count registered authors with a public local block event by the cutoff."""
    if len(authors) > 20:
        return {"status": "not_collected", "registered_editors": len(authors)}
    covered = 0
    count = 0
    for name in authors:
        rows, status, _ = paginated(
            lang, dict(list="logevents", letype="block", letitle=f"User:{name}",
                       leprop="type", lelimit=50, lestart=f"{end}T23:59:59Z"),
            lambda data: data["query"]["logevents"], limit=1,
        )
        if any(row.get("action") in {"block", "reblock"} for row in rows):
            covered += 1
            count += 1
        elif status == "ok" and not any("actionhidden" in row or not row.get("action") for row in rows):
            covered += 1
    return {
        "status": "ok" if covered == len(authors) else "partial",
        "registered_editors": len(authors), "covered_editors": covered,
        "editors_with_public_block": count if covered else (0 if not authors else None),
        "cutoff": str(end),
    }


def blocks_and_authors(rows, lang, revision_status, end):
    kinds = Counter(editor_class(row) for row in rows)
    authors = Counter(row["user"] for row in rows if editor_class(row) == "registered")
    if revision_status != "ok" or kinds["hidden"]:
        return kinds, metric(None, "partial"), {"status": "partial"}
    concentration = metric(max(authors.values()) / authors.total(), denominator=authors.total()) if authors else metric(None, "not_applicable")
    blocked, status, error = active_blocks(authors, lang)
    if blocked is None:
        return kinds, concentration, {"status": status, "http_status": error,
                                      "history": historical_blocks(authors, lang, end)}
    return kinds, concentration, {
        "status": "ok",
        "registered_editors": len(authors),
        "history": historical_blocks(authors, lang, end),
        "currently_blocked_editors": len(blocked),
        "edits_by_currently_blocked": sum(authors[user] for user in blocked),
        "registered_edits": authors.total(),
        "only_partial": sum(all("partial" in block or bool(block.get("restrictions")) for block in values)
                            for values in blocked.values()),
        "indefinite": sum(any(block.get("expiry") in {"infinity", "infinite", "indefinite", "never"}
                              for block in values) for values in blocked.values()),
    }


def classify(page, lang):
    if "disambiguation" in page.get("pageprops", {}):
        return {"status": "not_applicable", "model": MODEL, "items": []}
    try:
        response = request_json(
            TOPIC_ENDPOINT, body={"lang": lang, "page_id": page["pageid"], "threshold": 0.5},
        )
        results = response["prediction"]["results"]
        items = [{"topic": item["topic"], "score": item["score"]} for item in results if item["score"] >= 0.5]
    except (SourceError, KeyError, TypeError, ValueError):
        return {"status": "unavailable", "model": MODEL, "items": []}
    return {"status": "ok" if items else "unclassified", "model": MODEL, "items": items}


def analyze_article(title, lang, start, end, *, collect_details=True):
    page = metadata(title, lang)
    canonical = page["title"]
    history, revision_status, revision_error = revisions(page, lang, start, end)
    pageviews, views_status, views_error = views(canonical, lang, start, end)
    today_utc = datetime.now(timezone.utc).date()
    history_complete = revision_status == "ok"
    if history_complete and end >= today_utc:
        revision_status = "partial"
    days = day_range(start, end)
    edits = Counter(row["timestamp"][:10] for row in history)
    tag_rows = [row for row in history if isinstance(row.get("tags"), list)]
    reverted = Counter(row["timestamp"][:10] for row in tag_rows if "mw-reverted" in row["tags"])
    reverts = Counter(row["timestamp"][:10] for row in tag_rows if REVERT_ACTIONS.intersection(row["tags"]))
    revert_examples = {}
    for row in tag_rows:
        if REVERT_ACTIONS.intersection(row["tags"]):
            examples = revert_examples.setdefault(row["timestamp"][:10], [])
            if len(examples) < 3 and isinstance(row.get("revid"), int):
                examples.append(row["revid"])
    tags_status = revision_status if len(tag_rows) == len(history) else "partial"
    if collect_details:
        kinds, concentration, blocks = blocks_and_authors(history, lang, revision_status, end)
        events, events_status, events_error = protection_events(canonical, lang, start, end)
        topics = classify(page, lang)
        attention, cite = analyze_attention(page, lang, history, tags_status, end >= today_utc)
        attention["discussion"] = talk_activity(page, lang, start, end)
    else:
        kinds, concentration, blocks, events, events_status, events_error, topics, cite, attention = (None,) * 9

    stats = {
        "views": metric(sum(pageviews[day] for day in days if day in pageviews) if pageviews else None,
                        views_status, len(set(days) & pageviews.keys()), views_error),
        "edits": metric(len(history) if revision_status != "unavailable" else None, revision_status, error=revision_error),
        "reverted_edit_share": metric(reverted.total() / len(tag_rows) if tag_rows and tags_status == "ok" else None,
                                      "not_applicable" if not history and tags_status == "ok" else tags_status,
                                      len(tag_rows), revision_error),
    }
    if concentration is not None:
        stats["top_registered_share"] = concentration
    if not collect_details:
        return {"title": canonical, "page_id": page["pageid"], "stats": stats}

    timeline = [
        {"day": day, "views": pageviews.get(day),
         "edits": edits[day] if history_complete and day < str(today_utc) else edits.get(day),
         "edits_tagged_reverted": reverted[day] if tags_status == "ok" else reverted.get(day),
         "revert_actions": reverts[day] if tags_status == "ok" else reverts.get(day),
         "revert_examples": revert_examples.get(day, [])}
        for day in days
    ]
    attention["rhythm"] = editorial_rhythm(
        timeline, (row["user"] for row in history if editor_class(row) == "registered"),
        "ok" if revision_status == "ok" and not kinds["hidden"] else "partial",
    )

    today = datetime.now(timezone.utc).isoformat()
    return {
        "title": canonical, "original_input": title, "language": lang, "page_id": page["pageid"],
        "article_revision": page.get("lastrevid"), "article_url": page.get("canonicalurl"),
        "article_bytes": page.get("length"),
        "last_edit_at": next(iter(page.get("revisions", [])), {}).get("timestamp"),
        "article_badges": current_badges(page, lang),
        "collected_at": today, "stats": stats, "edit_author_types": kinds,
        "blocks": blocks, "topics": topics, "cite_unseen": cite, "attention": attention,
        "protection": {"current": [
            {"type": row["type"], "level": row["level"], "expiry": row.get("expiry")}
            for row in page.get("protection", []) if row.get("type") == "edit"
        ], "events": events, "events_status": events_status, "http_status": events_error},
        "timeline": timeline,
    }
