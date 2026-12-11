from wikimetron.metrics.annulations_par_section import diff_rows, revision_sections
from wikimetron.metrics.attention import link_findings
from wikimetron.metrics.discussion import summarize_discussion
from wikimetron.metrics.domaines_bloques import load_rules, rule_coverage
from wikimetron.metrics.recurrences_entre_articles import repeated_links
from wikimetron.metrics.references_demandees import article_sections
from wikimetron.metrics.sources_discutees import parse_ods


def test_section_matches_note_at_each_call_site_and_french_marker():
    sections = article_sections("""
      <sup class="reference"><a href="#cite_note-1">1</a></sup>
      <h2 id="Sources">Sources</h2>
      <p><span class="need_ref">Un passage</span><sup class="need_ref_tag">réf.</sup></p>
      <sup class="reference"><a href="#cite_note-1">1</a></sup>
    """, french=True)
    assert [row["notes"] for row in sections] == [{"cite_note-1"}, {"cite_note-1"}]
    assert sections[1]["requests"] == ["Un passage"]


def test_source_and_blocking_path_evidence(monkeypatch):
    from wikimetron.metrics import domaines_bloques
    monkeypatch.setattr(domaines_bloques, "source_page", lambda *_: (
        2, r"\bexample\.org\/promo\/.*" + "\n" + r"\bexample\.net\b" + "\n" + r"foo(a|b)",
    ))
    rules, paths, skipped, ref = load_rules("https://example.test", "Spam blacklist", 0)
    assert skipped == 1
    ods = parse_ods("{{Source ODS|nom=Exemple|url={{Utilisations domaine|example.org}}}}", 1)
    discussed, blocked = link_findings(["https://example.org/promo/x", "https://example.net", "https://noexample.org/"],
                                       ods, [("Local", rules, paths, skipped, ref)])
    assert [item["domain"] for item in discussed] == ["example.org"]
    assert {item["domain"] for item in blocked} == {"example.net", "example.org"}


def test_rule_counts_include_article_links_and_count_each_rule_once(monkeypatch):
    from wikimetron.metrics import attention, domaines_bloques
    monkeypatch.setattr(domaines_bloques, "source_page", lambda *_: (
        3, "# commentaire\n<pre>\n" + r"\bexample\.org\b" + "\n" + r"\bexample\.net\b" + "\n"
        + r"foo(a|b)" + "\n</pre>\n",
    ))
    rules, paths, skipped, ref = load_rules("https://example.test", "Spam blacklist", 1)
    lists = [("Local", rules, paths, skipped, ref), ("Indisponible", None, [], 0, None)]
    monkeypatch.setattr(attention, "blocked_sources", lambda _: lists)
    monkeypatch.setattr(attention, "get_snapshot", lambda: None)
    monkeypatch.setattr(attention, "current_mentions", lambda *_: [])
    monkeypatch.setattr(attention, "collect_diffs", lambda *_: {
        "status": "ok", "items": [{"kind": "recent", "urls": ["https://example.net"]}],
    })
    monkeypatch.setattr(attention, "parse_page", lambda *_, **__: {"text": """
        <p><a class="external text" href="https://example.org/a">premier lien</a>
        <a rel="mw:ExtLink" href="https://sub.example.org/b">second lien</a></p>
    """})

    report, _ = attention.analyze_attention({"lastrevid": 3, "pageid": 8}, "fr", [], "ok", False)
    assert report["block_lists"] == [
        {"label": "Local", "status": "partial", "source": ref, "total": 3, "checked": 2, "skipped": 1, "matched": 1},
        {"label": "Indisponible", "status": "unavailable", "source": None,
         "total": None, "checked": None, "skipped": None, "matched": None},
    ]
    assert rule_coverage(lists, [])[0]["matched"] == 0


def test_recent_block_lists_refresh_at_next_minute(monkeypatch):
    from wikimetron.metrics import domaines_bloques as blocks

    calls = []

    def source(*_):
        calls.append(True)
        return len(calls), r"\bexample\.org\b"

    monkeypatch.setattr(blocks, "source_page", source)
    blocks.recent_source_page.cache_clear()
    try:
        assert blocks.load_rules("https://example.test", "Spam blacklist", 10)[3].endswith("oldid=1")
        assert blocks.load_rules("https://example.test", "Spam blacklist", 10)[3].endswith("oldid=1")
        assert blocks.load_rules("https://example.test", "Spam blacklist", 11)[3].endswith("oldid=2")
    finally:
        blocks.recent_source_page.cache_clear()


def test_diff_section_only_when_added_line_has_unique_location():
    added, removed = diff_rows('<tr><td class="diff-deletedline">Ancien</td><td class="diff-addedline">Nouveau</td></tr>')
    assert added == ["Nouveau"] and removed == ["Ancien"]
    sections = [{"anchor": "A", "title": "A"}, {"anchor": "B", "title": "B"}]
    assert revision_sections("== A ==\nNouveau\n== B ==\nAncien", added, sections) == "A"
    assert revision_sections("== A ==\nNouveau\n== B ==\nNouveau", added, sections) is None


def test_recurrences_deduplicate_pages_and_keep_recent_distinct():
    def page(identifier, kind="reverted"):
        return {"language": "fr", "page_id": identifier, "title": str(identifier), "attention": {"diffs": {"items": [
            {"urls": ["https://example.org/source"], "kind": kind, "date": "2026-01-01", "diff": "/diff"},
        ]}}}

    assert len(repeated_links([page(1), page(1), page(2, "recent")])) == 0
    assert len(repeated_links([page(1), page(2)])[0]["articles"]) == 2


def test_discussion_keeps_total_and_section_coverage():
    report = summarize_discussion([{"revid": 3, "comment": "/* Sources */ précision"}, {"revid": 2}],
                                  "ok", "Discussion:Exemple", "https://fr.wikipedia.org")
    assert report["edits"] == 2
    assert report["with_section"] == 1
    assert report["threads"][0]["diff"].endswith("diff=3")


def test_reprise_after_seven_covered_days_and_unknown_gap():
    from wikimetron.metrics.rythme_editorial import editorial_rhythm
    days = [{"day": str(index), "edits": 0} for index in range(7)]
    entry = {"day": "7", "edits": 4}
    report = editorial_rhythm(days + [entry], ["a", "a", "b", "c", "d"], "ok")
    assert report["resumptions"] == [{"day": "7", "quiet_days": 7, "edits": 4}]
    assert report["contributors"]["leading_edits"] == 4
    days[3]["edits"] = None
    assert editorial_rhythm(days + [entry], [], "partial")["resumptions"] == []
