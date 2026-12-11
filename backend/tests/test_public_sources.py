import pytest

from wikimetron import public_sources
from wikimetron.metrics import spam_scan
from wikimetron.transport import SourceError


CAMPAIGN_HTML = """
<a href="/wiki/Wikip%C3%A9dia:No%C3%ABl_sans_IA/1_d%C3%A9cembre">1 déc. example.org</a>
<span>2 déc.</span>
<a href="https://elsewhere.test/wiki/Wikipédia:Noël_sans_IA/3_décembre">3 déc. wrong.test</a>
<a href="/wiki/Wikipédia:Noël_sans_IA/4_décembre">5 déc. wrong.test</a>
<a href="/wiki/Wikipédia:Noël_sans_IA/6_décembre">6 déc. sub. example .net</a>
"""


def test_campaign_only_matches_published_domains_as_editorial_context(monkeypatch):
    entries = public_sources.campaign_entries(CAMPAIGN_HTML)
    assert list(entries) == ["example.org", "sub.example.net"]
    assert entries["example.org"]["date"] == "2026-12-01"
    monkeypatch.setattr(spam_scan, "SOURCES", [source for source in public_sources.SOURCES if source.format == "campaign"])
    monkeypatch.setattr(spam_scan, "read_snapshot", lambda: {
        "noel-sans-ia-2026": {"status": "ok", "revision": 123, "details": entries},
    })
    links = ["https://info.example.org/a", "https://notexample.org/a"]
    results, coverage = spam_scan.editorial_matches(links, "fr")
    assert results[links[0]][0]["list"] == "Noël sans IA (2026)"
    assert results[links[1]] == []
    assert coverage[0]["matched_links"] == 1
    assert spam_scan.editorial_matches(links, "en")[1] == []


def test_relevé_keeps_the_last_success_on_error_and_tracks_new_versions(tmp_path, monkeypatch):
    source = next(item for item in public_sources.SOURCES if item.format == "campaign")
    monkeypatch.setattr(public_sources, "SOURCES", [source])
    path = tmp_path / "sources.json"
    monkeypatch.setattr(public_sources, "collect", lambda _: (1, ["first.test"], {}))
    assert public_sources.refresh(path)[source.key]["added"] is None

    def failed(_):
        raise SourceError(503)

    monkeypatch.setattr(public_sources, "collect", failed)
    stale = public_sources.refresh(path)[source.key]
    assert stale["revision"] == 1 and stale["status"] == "stale"
    monkeypatch.setattr(public_sources, "collect", lambda _: (2, ["second.test"], {}))
    updated = public_sources.refresh(path)[source.key]
    assert updated["status"] == "ok" and updated["added"] == updated["removed"] == 1
    assert updated["history"][0]["previous_revision"] == 1
    assert public_sources.refresh(path)[source.key]["history"] == updated["history"]


def test_domain_lines_cannot_be_interpreted_as_block_rules():
    entries = public_sources.domain_entries("example.org # commentaire", 42, public_sources.FR)
    assert entries["example.org"]["source"].endswith("oldid=42")
    with pytest.raises(ValueError):
        public_sources.domain_entries(r"\bexample\.org", 42, public_sources.FR)
