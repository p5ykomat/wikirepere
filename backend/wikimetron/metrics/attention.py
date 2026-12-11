"""Build the article map and attach public evidence to each observation."""

from collections import Counter
import logging
from time import time

from bs4 import BeautifulSoup

from ..transport import SourceError
from .annulations_par_section import collect_diffs
from .cite_unseen import get_snapshot, host, http_url, measure_references, parse_page, reference_links
from .domaines_bloques import blocked_matches, blocked_sources, rule_coverage
from .recurrences_entre_articles import address_key, current_mentions
from .references_demandees import article_sections
from .sources_discutees import discussed_sources, matching_domains

logger = logging.getLogger(__name__)


def link_findings(urls, discussions, lists):
    discussed = {}
    blocked = {}
    for value in urls:
        url = http_url(value)
        if not url:
            continue
        try:
            domain = host(url)
        except UnicodeError:
            continue
        for item in matching_domains(domain, discussions):
            discussed[(domain, item["source"])] = {**item, "domain": domain}
        for item in blocked_matches(domain, url.path, lists):
            blocked[(domain, item["list"], item["rule"])] = {**item, "domain": domain}
    return list(discussed.values()), list(blocked.values())


def analyze_attention(page, lang, rows, history_status, include_recent):
    wiki = f"https://{lang}.wikipedia.org"
    revision = page.get("lastrevid")
    if not revision:
        return {"status": "unavailable"}, {"status": "article_unavailable"}
    try:
        html = parse_page(wiki + "/w/api.php", oldid=revision, prop="text|revid")["text"]
        sections = article_sections(html, french=lang == "fr")
        notes = dict(reference_links(html))
    except (SourceError, ValueError, KeyError, TypeError, UnicodeError) as error:
        logger.warning("Article revision %s unavailable for attention: %s", revision, error)
        return {"status": "unavailable"}, {"status": "article_unavailable"}

    snapshot = get_snapshot()
    cite = {"status": "source_unavailable"}
    if snapshot:
        cite = {**measure_references(html, snapshot), "status": "ok", "article_revision": revision,
                "source_revision": snapshot.revision, "source_fetched_at": snapshot.fetched_at,
                "source_stale": time() - snapshot.fetched_at >= 86400}
    english_matches = {
        row["id"]: row["urls"] for row in cite.get("references", [])
    }

    discussions, ods_url = {}, None
    if lang == "fr" and (notes or rows):
        try:
            discussions, ods_url = discussed_sources()
        except (SourceError, ValueError, KeyError, IndexError, TypeError) as error:
            logger.warning("French source discussions unavailable: %s", error)
    lists = blocked_sources(wiki)
    article_links = {url.geturl() for links in notes.values() for url in links}
    article_links.update(link["href"] for link in BeautifulSoup(html, "html.parser").select(
        'a.external[href], a[rel~="mw:ExtLink"][href]'
    ))
    addresses = {(key[0], key[2]) for url in article_links if (key := address_key(url))}
    diffs = collect_diffs(wiki, rows, sections, include_recent, history_status)
    reverted_counts = Counter()
    for item in diffs["items"]:
        item["discussed"], item["blocked"] = link_findings(item["urls"], discussions, lists)
        if item["kind"] == "reverted" and item["extract"]:
            reverted_counts[item["section"]] += 1
    evidence = {note: link_findings((url.geturl() for url in links), discussions, lists)
                for note, links in notes.items()}
    article_url = f"{wiki}/w/index.php?oldid={revision}"
    for section in sections:
        note_ids = sorted(section.pop("notes") & notes.keys())
        section["notes_with_urls"] = len(note_ids)
        section["discussed"] = [{"note": note, **item} for note in note_ids for item in evidence[note][0]]
        section["blocked"] = [{"note": note, **item} for note in note_ids for item in evidence[note][1]]
        section["cite_unseen"] = [
            {"note": note, "domain": host(http_url(url)), "list": "Cite Unseen · Wikipédia en anglais",
             "source": f"https://meta.wikimedia.org/w/index.php?oldid={snapshot.revision}#enRspBlacklisted"}
            for note in note_ids for url in english_matches.get(note, [])
        ]
        section["reverted_additions"] = reverted_counts[section["anchor"]]
    candidates = [url for item in diffs["items"] for url in item["urls"]]
    for note, (discussed, blocked) in evidence.items():
        relevant_domains = {item["domain"] for item in discussed + blocked}
        candidates.extend(url.geturl() for url in notes[note] if url.hostname in relevant_domains)
    mentions = current_mentions(wiki, page["pageid"], candidates)
    if diffs["status"] == "ok" and reverted_counts[None]:
        diffs["status"] = "partial"
    return {
        "status": "ok", "article_url": article_url, "sections": sections, "cite_unseen_status": cite["status"],
        "reference_urls": sorted({url.geturl() for links in notes.values() for url in links}), "diffs": diffs, "current_mentions": mentions,
        "requests_status": "ok" if lang == "fr" else "not_applicable",
        "discussion_status": "ok" if ods_url else ("not_applicable" if lang != "fr" or not notes and not rows else "unavailable"),
        "discussion_source": ods_url,
        "block_lists": rule_coverage(lists, addresses),
        "unassigned_reverted_additions": reverted_counts[None],
    }, cite
