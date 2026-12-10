import time
from urllib.parse import urlsplit

import pytest
import requests

from wikimetron.metrics import cite_unseen as cu


def test_only_named_section_on_the_same_revision(monkeypatch):
    calls = []

    def parse(api, **params):
        calls.append(params)
        if "page" in params:
            return {"revid": 123, "tocdata": {"sections": [
                {"anchor": "enRspGenerallyReliable", "index": "8"},
                {"anchor": cu.SECTION, "index": "4"},
            ]}}
        return {
            "revid": 123,
            "wikitext": "=== enRspBlacklisted ===\n* {{CULink |url=example.com}}\n"
                        "* {{CULink |url=example.com}}",
        }

    monkeypatch.setattr(cu, "parse_page", parse)
    snapshot = cu.fetch_snapshot()
    assert snapshot.revision == 123
    assert snapshot.rules == (cu.Rule("example.com"),)
    assert calls[1] == {"oldid": 123, "section": "4", "prop": "wikitext|revid"}


@pytest.mark.parametrize("text", [
    "=== enRspGenerallyReliable ===\n{{CULink|url=example.com}}",
    "=== enRspBlacklisted ===\n{{CULink|url=example.com|date=>2020}}",
    "=== enRspBlacklisted ===",
])
def test_invalid_or_unsupported_snapshot(text):
    with pytest.raises(ValueError):
        cu.extract_rules(text)


@pytest.mark.parametrize(("url", "expected"), [
    ("https://sub.example.com/news/1", True),
    ("https://www.example.com/news/allowed/1", False),
    ("https://example.com/other", False),
    ("https://notexample.com/news/1", False),
    ("https://example.com.fake.org/news/1", False),
])
def test_domain_rules_and_exclusions(url, expected):
    rule = cu.Rule("example.com/news/", exclusions=("example.com/news/allowed/",))
    assert rule.matches(urlsplit(url)) is expected


def test_counts_rendered_notes_once_and_ignores_external_links():
    html = """
    <a href="https://example.com/external">outside</a>
    <ol class="references">
      <li id="cite_note-shared-1"><span class="reference-text">
        <a href="//example.com/ok">first</a> <a href="https://sub.example.com/more">second</a>
      </span></li>
      <li id="cite_note-shared-1"><span class="reference-text"><a href="//example.com/ok">first</a></span></li>
      <li id="cite_note-2"><span class="reference-text"><a href="https://different.org/a">other</a></span></li>
      <li id="cite_note-3"><span class="reference-text"><a href="/wiki/Livre">book</a></span></li>
    </ol>
    """
    snapshot = cu.Snapshot(1, time.time(), (cu.Rule("example.com"),))
    result = cu.measure_references(html, snapshot)
    assert result["matching_references"] == 1
    assert result["references_with_url"] == 2
    assert result["share"] == 0.5
    assert result["matching_domains"] == ["example.com", "sub.example.com"]
    assert cu.measure_references("<p>Sans notes</p>", snapshot)["share"] is None


def test_cache_survives_refresh_failure(monkeypatch, tmp_path):
    monkeypatch.setattr(cu, "CACHE_PATH", tmp_path / "cite.json")
    monkeypatch.setattr(cu, "_snapshot", None)
    monkeypatch.setattr(cu, "_next_refresh", 0)
    snapshot = cu.Snapshot(123, time.time() - 2 * cu.DAY, (cu.Rule("example.com"),))
    cu.save_snapshot(snapshot)

    def unavailable():
        raise requests.ConnectionError("fixture")

    monkeypatch.setattr(cu, "fetch_snapshot", unavailable)
    assert cu.get_snapshot() == snapshot
    assert cu.read_snapshot() == snapshot


def test_missing_source_and_missing_article_have_explicit_status(monkeypatch):
    monkeypatch.setattr(cu, "get_snapshot", lambda: None)
    assert cu.analyze_references(["Article"], "fr") == {"Article": {"status": "source_unavailable"}}
    monkeypatch.setattr(cu, "get_snapshot", lambda: cu.Snapshot(1, time.time(), (cu.Rule("example.org"),)))

    def failed(*args, **kwargs):
        raise requests.HTTPError("429")

    monkeypatch.setattr(cu, "parse_page", failed)
    assert cu.analyze_references(["Article"], "fr") == {"Article": {"status": "article_unavailable"}}
