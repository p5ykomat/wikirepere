"""Exercise the actual worker loop with a deterministic two-article analysis."""

from datetime import datetime, timezone
from importlib import import_module
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4

PHASE = sys.argv[1]
ROOT = Path(os.environ["WIKIREPERE_TASK_DIR"])


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def wait_for(child, predicate):
    until = time.monotonic() + 40
    while time.monotonic() < until:
        result = predicate()
        if result is not None:
            return result
        if child.poll() is not None:
            raise RuntimeError(f"Worker exited early with code {child.returncode}")
        time.sleep(0.1)
    raise RuntimeError("Timed out waiting for the worker checkpoint")


def run_child():
    api = import_module("wikimetron.api.main")
    worker = import_module("wikimetron.api.worker")
    phase = sys.argv[2]

    def fixture(title, lang, start, end):
        if title == "Fixture B" and phase == "first":
            # The worker calls the second article only after saving the first.
            os._exit(73)
        require(not (phase == "resume" and title == "Fixture A"), "Worker recomputed the first article")
        return {"title": title, "page_id": 1 if title == "Fixture A" else 2,
                "topics": {"items": []}, "stats": {}, "fixture": phase}

    api.analyze_article = fixture
    worker.main()


def run_parent():
    from wikimetron.tasks import TaskStore

    store = TaskStore()
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    pointer = ROOT / "validation.json"
    if PHASE == "first":
        require(not pointer.exists(), "Use a fresh validation directory for phase 1")
        task_id = str(uuid4())
        now = datetime.now(timezone.utc).isoformat()
        store.write(task_id, {
            "status": "queued", "created_at": now, "updated_at": now, "processed_pages": 0,
            "request": {"pages": ["Fixture A", "Fixture B"], "default_language": "fr",
                        "start_date": "2026-09-08", "end_date": "2026-12-06"},
        })
        pointer.write_text(json.dumps({"task_id": task_id}), encoding="utf-8")
    else:
        task_id = json.loads(pointer.read_text(encoding="utf-8"))["task_id"]
        saved = store.get(task_id)
        require(saved and saved["status"] == "running" and saved["processed_pages"] == 1,
                "Expected the interrupted task with one saved article")

    child = subprocess.Popen([sys.executable, "-u", __file__, "child", PHASE])
    try:
        if PHASE == "first":
            require(child.wait(timeout=45) == 73, "The expected interruption did not occur")
            saved = store.get(task_id)
            require(saved and saved["status"] == "running" and saved["processed_pages"] == 1,
                    "The first article was not saved before interruption")
            require(saved["checkpoint"]["pages"][0]["fixture"] == "first", "Unexpected checkpoint")
            print(f"CHECKPOINT_OK task={task_id} processed=1", flush=True)
        else:
            def completed():
                saved = store.get(task_id)
                return saved if saved and saved["status"] in {"completed", "error"} else None

            result = wait_for(child, completed)
            require(result["status"] == "completed" and result["processed_pages"] == 2,
                    result.get("error", "Expected two completed articles"))
            articles = result["results"]["pages"]
            require([(row["title"], row["fixture"]) for row in articles] ==
                    [("Fixture A", "first"), ("Fixture B", "resume")], "Unexpected recovered results")
            print(f"RESUME_OK task={task_id} processed=2 first_preserved=yes", flush=True)
    finally:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=5)


if PHASE == "child":
    run_child()
elif PHASE in {"first", "resume"}:
    run_parent()
else:
    raise SystemExit("Expected first or resume")
