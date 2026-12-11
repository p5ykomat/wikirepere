from datetime import datetime, timezone

from wikimetron import discovery


def test_discovers_articles_from_reverted_changes(monkeypatch):
    now = datetime(2026, 12, 11, 5, tzinfo=timezone.utc)
    calls = []

    def api(_, *, params):
        calls.append(params)
        if params["action"] == "query":
            return {"query": {"recentchanges": [
                {"pageid": 8, "revid": 44, "old_revid": 43, "tags": ["mw-reverted", "mw-undo"]},
                *[
                    {"pageid": page, "revid": rev, "old_revid": rev - 1, "tags": ["mw-reverted"],
                     "title": f"Article {page}", "timestamp": "2026-12-11T00:55:00Z"}
                    for page, rev in [(1, 10), (1, 12), (2, 20)]
                ],
            ]}}
        return {"compare": {"body": "<tr><td class='diff-addedline'>"
                "Un passage identique pour vérifier la découverte entre deux articles.</td></tr>"}}

    monkeypatch.setattr(discovery, "request_json", api)
    monkeypatch.setattr(discovery, "minilm_pairs", lambda _: {"status": "unavailable", "items": []})
    stages = []
    result = discovery.discover(now.date(), now.date(), lambda value: stages.append(value["collection"]["done"]), now=now)
    assert calls[0]["rctag"] == "mw-reverted"
    assert calls[0]["rcend"] == "2026-12-11T05:00:00Z"
    assert [row["torev"] for row in calls[1:]] == [10, 20]
    assert result["exact_count"] == 1
    assert result["exact"][0]["right"]["title"] == "Article 2"
    assert result["coverage"]["read_diffs"] == 2
    assert stages == [0, 1, 1]
