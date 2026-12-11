from datetime import datetime, timezone

from wikimetron import circulation


def test_track_counts_distinct_pages_and_shows_additions_and_removals(monkeypatch):
    now = datetime(2026, 12, 11, 12, tzinfo=timezone.utc)
    day = now.date().replace(day=10)
    excerpt = "Ce passage est ajouté ici pour tester le suivi éditorial"
    link = "https://example.org/source"

    def rows(chosen, _):
        count = 4 if chosen == day else 1
        return ({i: {"pageid": i % 3, "old_revid": 100, "timestamp": f"{chosen}T09:00:00Z",
                     "title": f"Article {i % 3}"} for i in range(1, count + 1)}, 0)

    def diff(revid, _):
        link_cell = "diff-deletedline" if revid == 4 else "diff-addedline"
        return (f'<tr><td class="{link_cell}">{link}</td></tr>'
                f'<tr><td class="diff-addedline">{excerpt}</td></tr>')

    monkeypatch.setattr(circulation, "sampled_rows", rows)
    monkeypatch.setattr(circulation, "public_diff", diff)
    monkeypatch.setattr(circulation, "indexed_rows", lambda *_: ({}, 0, 0))
    monkeypatch.setattr(circulation, "search_excerpt", lambda _: ([], "ok"))
    monkeypatch.setattr(circulation, "current_excerpt", lambda *_: {"status": "ok", "pages": []})
    monkeypatch.setattr(circulation, "current_mentions", lambda *_, **__: [{"status": "ok", "pages": []}])
    report = circulation.track(day, excerpt, link, lambda _: None, now=now)
    last = report["days"][-1]
    assert last["excerpt_articles"] == last["link_articles"] == 3
    assert [row["direction"] for row in last["link_events"]] == ["added", "added", "added", "removed"]
    assert all(not signal["comparable"] for signal in report["signals"].values())
    assert report["days"][0]["day"] == "2026-11-19"


def test_acceleration_requires_comparable_coverage():
    day = {"excerpt_articles": 3, "link_articles": 3, "sampled": 8, "selected": 8, "checked": 8,
           "failed_slots": 0, "failed_targeted": 0, "capped_targeted": 0,
           "method": "minilm", "model_status": "ok"}
    reports = [dict(day, excerpt_articles=0)] * 3 + [day]
    assert circulation.acceleration(reports, "excerpt")["increase"]
    reports[1] = dict(day, checked=7)
    assert circulation.acceleration(reports, "excerpt") == {"baseline": None, "increase": False, "comparable": False}
