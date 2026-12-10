"""Run without dependencies on Toolforge. Compare its JSON locally with --compare."""

import argparse
import json
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

ARTICLES = ("Marie Curie", "Breitbart News", "Change.org", "Changement climatique")
AGENT = "WikiRepere-audit/0.1 (https://github.com/p5ykomat)"


def probe_article(title):
    name = quote(title.replace(" ", "_"), safe="")
    data = {
        "filters": [{"field": "is_part_of.identifier", "value": "frwiki"}],
        "fields": ["name", "version.identifier", "is_part_of.identifier", "references"],
    }
    request = Request(
        f"https://api.enterprise.wikimedia.com/v2/structured-contents/{name}",
        data=json.dumps(data).encode(),
        headers={"User-Agent": AGENT, "Content-Type": "application/json", "Accept": "application/json"},
    )
    started = time.monotonic()
    try:
        with urlopen(request, timeout=30) as response:
            payload = json.load(response)
        article, = (item for item in payload if item["is_part_of"]["identifier"] == "frwiki")
        revision = article["version"]["identifier"]
        references = article["references"]
        if not isinstance(references, list) or not isinstance(revision, int):
            raise ValueError("Unexpected revision or references")
        return {
            "title": title, "status": "ok", "revision": revision, "references": references,
            "seconds": round(time.monotonic() - started, 3),
        }
    except HTTPError as error:
        return {"title": title, "status": "http_error", "code": error.code}
    except (URLError, OSError, ValueError, TypeError, KeyError) as error:
        return {"title": title, "status": "probe_error", "reason": type(error).__name__}


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def compare(probe):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    from wikimetron.metrics.cite_unseen import http_url, parse_page, reference_links

    if probe["status"] != "ok":
        return probe
    revision = probe["revision"]
    article = parse_page("https://fr.wikipedia.org/w/api.php", oldid=revision, prop="text|revid")
    if article["revid"] != revision:
        raise ValueError("MediaWiki revision mismatch")

    refs = dict(reference_links(article["text"]))
    mediawiki = {url.geturl() for urls in refs.values() for url in urls}
    enterprise = set()
    enterprise_with_url = 0
    for reference in probe["references"]:
        candidates = [http_url(value.strip()) for value in strings(reference)]
        urls = {url.geturl() for url in candidates if url}
        if urls:
            enterprise_with_url += 1
            enterprise.update(urls)
    return {
        "title": probe["title"], "status": "same_revision", "revision": revision,
        "seconds_enterprise": probe["seconds"],
        "mediawiki_references_with_url": len(refs),
        "enterprise_records_with_url_value": enterprise_with_url,
        "urls_in_both": len(mediawiki & enterprise),
        "urls_only_mediawiki": sorted(mediawiki - enterprise),
        "urls_only_enterprise": sorted(enterprise - mediawiki),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", type=Path)
    args = parser.parse_args()
    if args.compare:
        probes = json.loads(args.compare.read_text(encoding="utf-8-sig"))
        rows = [compare(probe) for probe in probes]
    else:
        rows = [probe_article(title) for title in ARTICLES]
    print(json.dumps(rows, ensure_ascii=True, indent=2))
    return 0 if all(row["status"] in {"ok", "same_revision"} for row in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
