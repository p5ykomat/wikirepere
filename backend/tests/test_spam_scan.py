from wikimetron.metrics import spam_scan


def test_complex_rules_and_exceptions_count_once(monkeypatch):
    def sources(wiki, title):
        if title.endswith("whitelist"):
            return 15, r"\bexample\.org/promo/archive"
        if wiki == spam_scan.META:
            return 16, r"\bother\.org"
        return 17, "# commentaire\n" + r"\bexample\.org/(?:promo|offres)/" + "\n" + r"invalid("

    monkeypatch.setattr(spam_scan, "source_page", sources)
    spam_scan.compile_list.cache_clear()
    urls = ["https://example.org/promo/article", "https://example.org/promo/archive"]
    try:
        rows, lists = spam_scan.attribute(urls, "https://fr.wikipedia.org")
    finally:
        spam_scan.compile_list.cache_clear()
    assert rows[urls[0]]["rules"][0]["line"] == 2
    assert not rows[urls[0]]["exceptions"]
    assert rows[urls[1]]["exceptions"][0]["list"] == "Exceptions locales"
    assert (lists[0]["total"], lists[0]["checked"], lists[0]["skipped"], lists[0]["matched"]) == (2, 1, 1, 1)


def test_next_control_reads_newly_published_rule(monkeypatch):
    domain = "https://example.org/promo/article"
    revision = 100

    def sources(_, title):
        if title == "MediaWiki:Spam-blacklist" and revision == 101:
            return revision, r"\bexample\.org/(?:promo|offres)/"
        return revision, ""

    monkeypatch.setattr(spam_scan, "source_page", sources)
    first, _ = spam_scan.attribute([domain], "https://fr.wikipedia.org")
    revision = 101
    refreshed, lists = spam_scan.attribute([domain], "https://fr.wikipedia.org")
    assert first[domain]["rules"] == []
    assert refreshed[domain]["rules"][0]["source"].endswith("oldid=101")
    assert lists[0]["matched"] == 1


def test_resolves_positive_batch_without_assuming_every_link_is_blocked(monkeypatch):
    blocked = "https://example.org/promo/article"
    other = "https://example.net/"

    def result(_, *, params, **kwargs):
        links = params["url"].strip("\x1f").split("\x1f")
        return {"spamblacklist": {"result": "blacklisted" if blocked in links else "ok"}}

    monkeypatch.setattr(spam_scan, "request_json", result)
    assert spam_scan.official_status("api", [blocked, other]) == {blocked: "blocked", other: "clear"}


def test_article_link_positions_include_sections_and_notes():
    links = spam_scan.article_links("""
        <h2 id="Sources">Sources</h2>
        <a class="external text" href="https://example.org/a">Lien</a>
        <li id="cite_note-1"><a href="https://example.org/a">Note</a></li>
    """)
    assert list(links["https://example.org/a"].values()) == [
        {"label": "Sources", "note": False, "anchor": "Sources"},
        {"label": "1", "note": True, "anchor": "cite_note-1"},
    ]
