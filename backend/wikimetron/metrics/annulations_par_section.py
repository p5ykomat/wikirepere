"""Read bounded public diffs and locate added lines in the exact target revision."""

from collections import Counter
import re
from urllib.parse import quote

from bs4 import BeautifulSoup
import mwparserfromhell

from ..transport import SourceError, request_json
from .cite_unseen import http_url

DIFF_LIMIT = 12
RECENT_LIMIT = 4
URL = re.compile(r"https?://[^\s<>\[\]{}|\"']+", re.I)
HEADING = re.compile(r"^\s*(={2,6})\s*(.*?)\s*\1\s*$")


def revision_sections(text, additions, current_sections):
    sections = {}
    for row in current_sections:
        sections.setdefault(row["title"].casefold(), []).append(row["anchor"])
    locations = {}
    anchor = ""
    for line in text.splitlines():
        heading = HEADING.fullmatch(line)
        if heading:
            candidates = sections.get(heading[2].casefold(), [])
            anchor = candidates[0] if len(candidates) == 1 else None
        line = line.strip()
        if line:
            locations.setdefault(line, set()).add(anchor)
    candidates = set().union(*(locations.get(line, set()) for line in additions))
    return next(iter(candidates)) if len(candidates) == 1 else None


def revision_contents(wiki, selected):
    if not selected:
        return {}
    payload = request_json(wiki + "/w/api.php", params={
        "action": "query", "format": "json", "formatversion": 2, "maxlag": 5,
        "revids": "|".join(str(row["revid"]) for row in selected),
        "prop": "revisions", "rvslots": "main", "rvprop": "ids|content",
    })
    return {row["revid"]: row.get("slots", {}).get("main", {}).get("content", "")
            for page in payload["query"]["pages"] for row in page.get("revisions", [])}


def diff_rows(body):
    soup = BeautifulSoup(body, "html.parser")
    added = []
    removed = []
    for row in soup.select("tr"):
        for cell, target in [(row.select_one(".diff-addedline"), added),
                             (row.select_one(".diff-deletedline"), removed)]:
            if cell:
                target.append(cell.get_text().strip())
    return added, removed


def added_passages(body, *, discussion=False):
    """Use complete new lines or explicitly inserted text in changed lines."""
    soup = BeautifulSoup(body, "html.parser")
    result = []
    for row in soup.select("tr"):
        cell = row.select_one("td.diff-addedline")
        if not cell:
            continue
        chunks = [node.get_text() for node in cell.select("ins.diffchange")] if row.select_one(
            "td.diff-deletedline") else [cell.get_text()]
        for raw in chunks:
            if discussion:
                raw = raw.lstrip(" :*#")
            if raw.lstrip().startswith(("=", "|", "*", "!", "#", ":")):
                continue
            raw = re.sub(r"<ref\b[^>]*>.*?</ref>|<ref\b[^>]*/\s*>|<!--.*?-->", " ", raw, flags=re.I | re.S)
            raw = re.sub(r"\[\[(?:(?:discussion[ _])?utilisat(?:eur|rice)|user(?:[ _]talk)?|"
                         r"spécial:(?:contributions|diff))\s*:[^\]]+\]\]", "", raw, flags=re.I)
            text = mwparserfromhell.parse(raw).strip_code()
            text = " ".join(URL.sub("", text).split())
            for sentence in re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-ÖØ-Þ«])", text):
                if len(sentence.split()) >= 8:
                    result.append(sentence[:1200])
    return list(dict.fromkeys(result))[:4]


def collect_diffs(wiki, rows, sections, include_recent, history_status):
    recent = sorted((row for row in rows if isinstance(row.get("revid"), int)),
                    key=lambda row: row["timestamp"], reverse=True)
    reverted = [row for row in recent if "mw-reverted" in (row.get("tags") or [])]
    pending = [row for row in recent if isinstance(row.get("tags"), list)
               and "mw-reverted" not in row["tags"]][:RECENT_LIMIT] if include_recent else []
    selected = reverted[:DIFF_LIMIT] + pending
    try:
        contents = revision_contents(wiki, selected)
    except (SourceError, KeyError, TypeError):
        contents = {}
    items = []
    failures = Counter()
    for row in selected:
        revision = row["revid"]
        kind = "reverted" if "mw-reverted" in row["tags"] else "recent"
        parent = row.get("parentid")
        try:
            if not parent:
                raise ValueError("Pas de révision parente")
            payload = request_json(wiki + "/w/api.php", params={
                "action": "compare", "format": "json", "formatversion": 2, "maxlag": 5,
                "fromrev": parent, "torev": revision, "prop": "diff",
            })
            added, removed = diff_rows(payload["compare"]["body"])
        except (SourceError, KeyError, TypeError, ValueError):
            failures[kind] += 1
            continue
        removed_urls = set(URL.findall("\n".join(removed)))
        links = [url for url in dict.fromkeys(URL.findall("\n".join(added))) if url not in removed_urls]
        items.append({"id": revision, "kind": kind, "date": row["timestamp"],
                      "section": revision_sections(contents.get(revision, ""), added, sections),
                      "diff": f"{wiki}/w/index.php?diff={revision}&oldid={parent}",
                      "urls": [url for url in links if len(url) <= 2048 and http_url(url)],
                      "extract": " ".join(line for line in added if line not in removed)[:600],
                      "additions": added_passages(payload["compare"]["body"]) if kind == "reverted" else []})
    status = "ok" if history_status == "ok" and len(reverted) <= DIFF_LIMIT and not failures["reverted"] else "partial"
    return {"items": items, "observed_reverted": len(reverted), "attempted_reverted": min(len(reverted), DIFF_LIMIT),
            "attempted_recent": len(pending), "status": status, "failures": dict(failures)}
