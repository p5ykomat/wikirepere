from uuid import uuid4

import pytest

from wikimetron.api import main
from wikimetron.tasks import TaskStore


def test_task_checkpoint_and_private_files(tmp_path):
    task_id = str(uuid4())
    store = TaskStore(tmp_path)
    assert store.get(task_id) is None
    store.write(task_id, {"status": "running", "processed_pages": 1, "checkpoint": {"pages": []}})
    assert list(store.jobs())[0][1]["processed_pages"] == 1
    store.write(task_id, {"status": "completed", "processed_pages": 2})
    assert store.get(task_id) == {"status": "completed", "processed_pages": 2}
    assert [path.name for path in tmp_path.iterdir()] == [task_id + ".json"]
    assert store.get("../secret") is None


def test_resume_preserves_completed_articles(monkeypatch, tmp_path):
    store = TaskStore(tmp_path)
    monkeypatch.setattr(main, "task_store", store)
    monkeypatch.setattr(main, "load_corpus", lambda: None)
    analyzed = []

    def next_article(title, lang, first, last):
        analyzed.append(title)
        return {"title": title, "page_id": 2, "stats": {}, "topics": {"items": []}}

    monkeypatch.setattr(main, "analyze_article", next_article)
    task_id = str(uuid4())
    existing = {"title": "Article A", "page_id": 1}
    store.write(task_id, {"status": "queued", "processed_pages": 1,
                          "checkpoint": {"pages": [existing], "unavailable": []}})
    main.run_analysis_background(task_id, {
        "pages": ["Article A", "Article B"], "default_language": "fr",
        "start_date": "2026-09-08", "end_date": "2026-12-06",
    })
    result = store.get(task_id)
    assert analyzed == ["Article B"]
    assert result["processed_pages"] == 2
    assert result["status"] == "completed"
    assert result["results"]["pages"][0] == existing


@pytest.mark.parametrize("title", [
    "https://fr.wikipedia.org.example.net/wiki/Earth",
    "https://fr.wikipedia.org:8080/wiki/Lune",
    "https://fr.wikipedia.org/wiki/Titre%7cFaux",
])
def test_article_input_rejects_noncanonical_hosts_and_bad_titles(title):
    with pytest.raises(ValueError):
        main.prepare_pages_and_languages([title])
