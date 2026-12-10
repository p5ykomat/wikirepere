from wikimetron import editorial_models as models
from wikimetron.metrics.annulations_par_section import added_passages


def test_diff_passages_exclude_context_removed_and_unmodified_text():
    source = """
    <tr><td class="diff-deletedline">Ancienne phrase qui ne doit pas compter dans le rapport.</td>
    <td class="diff-addedline">Contexte qui ne doit pas être pris pour un ajout.
      <ins class="diffchange">Ce nouveau passage contient assez de mots pour la comparaison.</ins></td></tr>
    <tr><td class="diff-addedline">Cette seconde phrase constitue une nouvelle ligne dans cette version.</td></tr>
    """
    assert added_passages(source) == [
        "Ce nouveau passage contient assez de mots pour la comparaison.",
        "Cette seconde phrase constitue une nouvelle ligne dans cette version.",
    ]


def test_exact_pair_uses_two_articles_and_complete_excerpts():
    a = {"page_id": 1, "text": "Phrase identique", "literal_complete": True}
    b = {"page_id": 2, "text": "Phrase  identique", "literal_complete": True}
    c = {**b, "literal_complete": False}
    assert models.exact_pairs([a, b, c]) == [{"left": a, "right": b}]


def test_enterprise_revision_mismatch_never_attaches_scores(monkeypatch):
    monkeypatch.setattr(models, "request_json", lambda *args, **kwargs: [
        {"is_part_of": {"identifier": "frwiki"}, "version": {"identifier": 8, "scores": {"referenceneed": 1}}}
    ])
    report = models.enterprise_article({"article_revision": 7, "language": "fr", "title": "Article"})
    assert report["status"] == "revision_mismatch"
    assert "signals" not in report


def test_discussion_rejects_unverifiable_evidence(monkeypatch):
    monkeypatch.setattr(models, "added_passages", lambda *args, **kwargs: ["Un argument documenté dans le diff fourni"])
    monkeypatch.setattr(models, "request_json", lambda *args, **kwargs: {"compare": {"body": "unused"}})
    monkeypatch.setattr(models, "qwen", lambda *args: {"points": [{"summary": "Point", "evidence": [42]}]})
    page = {"language": "fr", "attention": {"discussion": {"threads": [
        {"title": "Sources", "diff": "https://fr.wikipedia.org/w/index.php?diff=3", "revision_id": 3, "parent_id": 2}
    ]}}}
    assert models.discussion_summary(page)["status"] == "unavailable"


def test_resume_enrichments_preserves_previous_results():
    snapshots = []
    result = models.analyze_enrichments([], {"claims": {"report": {"status": "ok", "items": []}}},
                                        lambda specs, done: snapshots.append(len(done["claims"])))
    assert result["claims"]["status"] == "ok"
    assert result["semantic"]["status"] == "not_applicable"
    assert snapshots == [1, 1]
