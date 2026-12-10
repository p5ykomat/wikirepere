"""Single external worker. Run through Toolforge Jobs with the shared task directory."""

import os
import time

from wikimetron.api.main import run_analysis_background, task_store


def main():
    import fcntl

    task_store.path.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (task_store.path / "worker.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for task_id, job in sorted(task_store.jobs(), key=lambda item: item[1]["created_at"]):
            if job["status"] == "running":
                job["status"] = "queued"
                task_store.write(task_id, job)
        while True:
            work = [(task_id, job) for task_id, job in task_store.jobs() if job["status"] == "queued"]
            if work:
                task_id, job = min(work, key=lambda item: item[1]["created_at"])
                run_analysis_background(task_id, job["request"])
            else:
                time.sleep(2)


if __name__ == "__main__":
    if os.getenv("WIKIREPERE_WORKER") != "external":
        raise SystemExit("Set WIKIREPERE_WORKER=external for both the web service and the worker.")
    main()
