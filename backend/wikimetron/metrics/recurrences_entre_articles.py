"""Find exact public links shared across the articles of one report."""

from collections import defaultdict
from urllib.parse import quote

from ..transport import SourceError, request_json

from .cite_unseen import host, http_url


def address_key(value):
    url = http_url(value)
    if url:
        try:
            return host(url), url.port, url.path or "/", url.query
        except (UnicodeError, ValueError):
            pass
    return None


def current_mentions(wiki, page_id, candidates, *, max_requests=1):
    """Sample current links on other main-namespace pages for two selected URLs."""
    results = []
    unique = {}
    for value in candidates:
        key = address_key(value)
        if key and key[1] is None:
            unique.setdefault(key, value)
    for key, value in list(unique.items())[:2]:
        query = key[0] + key[2] + ("?" + key[3] if key[3] else "")
        pages = {}
        continuation = {}
        status = "partial"
        for attempt in range(max_requests):
            try:
                data = request_json(wiki + "/w/api.php", params={
                    "action": "query", "format": "json", "formatversion": 2, "maxlag": 5,
                    "list": "exturlusage", "euquery": query, "eunamespace": 0,
                    "eulimit": 100 if max_requests > 1 else 20, **continuation,
                })
                for row in data["query"]["exturlusage"]:
                    if row["pageid"] != page_id and address_key(row["url"]) == key:
                        pages[row["pageid"]] = {
                            "title": row["title"], "url": f"{wiki}/wiki/{quote(row['title'].replace(' ', '_'))}",
                        }
            except (SourceError, KeyError, TypeError):
                status = "unavailable" if not attempt else "partial"
                break
            continuation = data.get("continue")
            if not continuation:
                status = "ok"
                break
        results.append({"url": value, "status": status, "pages": list(pages.values())})
    return results


def repeated_links(pages):
    groups = defaultdict(dict)
    for page in pages:
        for item in page.get("attention", {}).get("diffs", {}).get("items", []):
            for value in item["urls"]:
                address = address_key(value)
                if address is None:
                    continue
                key = (item["kind"], *address)
                page_key = (page["language"], page["page_id"])
                group = groups[key]
                group.setdefault(page_key, {"title": page["title"], "wiki": page["language"], "diffs": []})
                group[page_key]["diffs"].append({"url": value, "diff": item["diff"], "date": item["date"]})
    results = [{"kind": key[0], "url": next(iter(group.values()))["diffs"][0]["url"],
                "articles": list(group.values())}
               for key, group in groups.items() if len(group) > 1]
    return sorted(results, key=lambda group: (-len(group["articles"]), group["url"]))
