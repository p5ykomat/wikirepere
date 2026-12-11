from wikimetron import live


def event(**overrides):
    return {"wiki": "frwiki", "namespace": 0, "bot": False, "type": "edit", "timestamp": 120,
            "title": "Article", "revision": {"old": 1, "new": 2}, "length": {"old": 200, "new": 300},
            "user": "Utilisateur hors rapport", **overrides}


def test_live_feed_excludes_bots_other_wikis_and_namespaces():
    assert all(live.eligible(event(**updates)) is None for updates in [
        {"wiki": "enwiki"}, {"namespace": 1}, {"bot": True}, {"type": "log"}, {"bot": None},
    ])
    assert "user" not in live.eligible(event())
    assert live.eligible(event(type="new", revision={"new": 3}))["parent"] == 0


def test_review_signals_and_quote_require_diff_evidence(monkeypatch):
    row = live.eligible(event())
    monkeypatch.setattr(live, "excerpt_changes", lambda _: ([], "1998", "1997<ref>"))
    assert live.inspect(row)["signals"] == ["reference_removed", "number_changed"]
    monkeypatch.setattr(live, "qwen", lambda *_: {"change": "La date change", "question": "Quelle est la date ?", "preuve": "1998"})
    assert live.explain(row)["side"] == "après"
    monkeypatch.setattr(live, "qwen", lambda *_: {"change": "La date change", "question": "Quelle est la date ?", "preuve": "1999"})
    assert live.explain(row)["status"] == "insufficient"


def test_sse_frames_are_parsed():
    assert list(live.sse_events([": keepalive", 'data: {"wiki":', 'data: "frwiki"}', "", "data: broken", ""])) == [
        None, {"wiki": "frwiki"}
    ]
