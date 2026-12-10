"""Atomic job snapshots for local development and a single Toolforge worker."""

from datetime import datetime
import json
import os
from pathlib import Path
import tempfile
from uuid import UUID


class TaskStore:
    def __init__(self, path=None):
        self.path = Path(path or os.getenv("WIKIREPERE_TASK_DIR", ".cache/tasks")).resolve()

    def file(self, task_id):
        if str(UUID(task_id)) != task_id:
            raise ValueError("Invalid task ID")
        return self.path / f"{task_id}.json"

    def get(self, task_id):
        try:
            return json.loads(self.file(task_id).read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            return None

    def write(self, task_id, data):
        path = self.file(task_id)
        self.path.mkdir(mode=0o700, parents=True, exist_ok=True)
        file = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path, delete=False)
        temporary = Path(file.name)
        try:
            with file:
                json.dump(data, file, ensure_ascii=False, allow_nan=False)
                file.flush()
                os.fsync(file.fileno())
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)

    def jobs(self):
        for path in self.path.glob("*.json"):
            job = self.get(path.stem)
            if job:
                yield path.stem, job

    def prune(self, ttl_seconds):
        now = datetime.now().timestamp()
        for task_id, task in self.jobs():
            time = datetime.fromisoformat(task["updated_at"]).timestamp()
            if now - time > ttl_seconds and task["status"] in {"completed", "error"}:
                self.file(task_id).unlink(missing_ok=True)
