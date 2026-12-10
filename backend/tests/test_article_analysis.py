from datetime import date

from wikimetron import article_analysis as a
from wikimetron import corpus
from wikimetron import transport


def test_paginated_rate_limit_keeps_partial_rows(monkeypatch):
    outcomes = iter([
        {"items": [{"revid": 7}], "continue": {"rvcontinue": "next"}},
        transport.SourceError(429),
    ])

    def call(*args, **kwargs):
        result = next(outcomes)
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(a, "action", call)
    assert a.paginated("fr", {}, lambda result: result["items"]) == ([{"revid": 7}], "partial", 429)


def test_empty_history_and_failed_views_are_different(monkeypatch):
    monkeypatch.setattr(a, "metadata", lambda *args: {"title": "Article", "pageid": 11})
    monkeypatch.setattr(a, "revisions", lambda *args: ([], "ok", None))
    monkeypatch.setattr(a, "views", lambda *args: ({}, "unavailable", 429))
    result = a.analyze_article("Article", "fr", date(2026, 9, 8), date(2026, 9, 10), collect_details=False)
    assert result["stats"]["views"] == a.metric(None, "unavailable", 0, 429)
    assert result["stats"]["edits"]["value"] == 0
    assert result["stats"]["reverted_edit_share"]["status"] == "not_applicable"


def test_revert_tags_distinguish_edit_from_revert_action(monkeypatch):
    monkeypatch.setattr(a, "metadata", lambda *args: {"title": "Article", "pageid": 11})
    rows = [{"timestamp": "2026-09-08T02:05:00Z", "tags": ["mw-reverted"]},
            {"timestamp": "2026-09-08T02:06:00Z", "tags": ["mw-undo"], "revid": 42}]
    monkeypatch.setattr(a, "revisions", lambda *args: (rows, "ok", None))
    monkeypatch.setattr(a, "views", lambda *args: ({"2026-09-08": 0}, "ok", None))
    monkeypatch.setattr(a, "protection_events", lambda *args: ([], "ok", None))
    monkeypatch.setattr(a, "classify", lambda *args: {"items": []})
    monkeypatch.setattr(a, "analyze_attention", lambda *args: ({}, {"status": "ok"}))
    result = a.analyze_article("Article", "fr", date(2026, 9, 8), date(2026, 9, 8))
    assert result["stats"]["reverted_edit_share"]["value"] == .5
    assert result["timeline"][0] == {
        "day": "2026-09-08", "views": 0, "edits": 2, "edits_tagged_reverted": 1,
        "revert_actions": 1, "revert_examples": [42]
    }


def test_cooldown_does_not_repeat_long_limited_request(monkeypatch):
    calls = []

    class Limited:
        status_code = 429
        headers = {"Retry-After": "120"}

    monkeypatch.setattr(transport.requests, "request", lambda *args, **kwargs: calls.append(args) or Limited())
    monkeypatch.setattr(transport, "_cooldown", {})
    for _ in range(2):
        try:
            transport.request_json("https://example.test")
        except transport.SourceError as error:
            assert error.status == 429
            assert error.retry_after >= 118
        else:
            raise AssertionError("rate limit expected")
    assert len(calls) == 1


def test_percentile_excludes_incomplete_data_and_article_itself():
    first, last = date(2026, 9, 8), date(2026, 12, 6)
    article = {"page_id": 1, "stats": {"edits": a.metric(15)},
               "topics": {"items": [{"topic": "History_and_Society.Politics_and_government"}]}}
    dataset = {"period": {"start": str(first), "end": str(last)}, "groups": {
        "politics-and-government": {"observations": [
            {"page_id": i, "stats": {"edits": a.metric(i, "partial" if i == 2 else "ok")}}
            for i in range(1, 41)
        ]},
    }}
    group = corpus.comparison(article, dataset, first, last)["groups"][0]
    assert group["suggested"] is True
    assert group["metrics"]["edits"]["observations"] == 38
    assert group["metrics"]["edits"]["median"] == 21.5
    assert corpus.comparison(article, dataset, first, first)["groups"][0]["metrics"]["edits"]["status"] == "incompatible_period"

def test_comparison_uses_similar_lengths_when_sample_is_large_enough():
    first = last = date(2026, 9, 8)
    article = {"page_id": 1000, "article_bytes": 1000, "stats": {"edits": a.metric(4)},
               "topics": {"items": []}}
    members = [{"page_id": i, "bytes": 1000 if i <= 30 else 100_000} for i in range(1, 41)]
    rows = [{"page_id": i, "stats": {"edits": a.metric(i)}} for i in range(1, 41)]
    dataset = {"period": {"start": str(first), "end": str(last)}, "groups": {
        "physics": {"members": members, "observations": rows},
    }}
    result = corpus.comparison(article, dataset, first, last)["groups"][3]["metrics"]["edits"]
    assert result["scope"] == "similar_length"
    assert result["observations"] == 30
    assert result["median"] == 15.5
