#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
export PYTHONPATH="$PWD/backend"
export WIKIREPERE_WORKER=external
export WIKIREPERE_TASK_DIR="$PWD/test-tasks"
export WIKIREPERE_CITE_UNSEEN_CACHE="$PWD/test-cache/cite_unseen.json"
export PIP_DISABLE_PIP_VERSION_CHECK=1
if [ ! -f .venv/.wikirepere-test-ready ]; then
    python3 -m venv .venv
    .venv/bin/python -m pip install -q --retries 2 --timeout 20 -r requirements-smoke.txt
    touch .venv/.wikirepere-test-ready
fi

case "${1:-}" in
    enterprise)
        probe_status=0
        .venv/bin/python scripts/probe_enterprise.py > enterprise-probe.json || probe_status=$?
        .venv/bin/python - <<'PY'
import json
from pathlib import Path
for row in json.loads(Path("enterprise-probe.json").read_text()):
    print(row["title"], row["status"], row.get("code", ""), "revision", row.get("revision", "-"))
PY
        .venv/bin/python scripts/probe_enterprise.py --compare enterprise-probe.json > enterprise-comparison.json || probe_status=$?
        if [ "$probe_status" -eq 0 ]; then
            echo "ENTERPRISE_OK: four articles compared on the same MediaWiki revisions"
        fi
        exit "$probe_status"
        ;;
    first|resume)
        exec .venv/bin/python -u scripts/test_toolforge_resume.py "$1"
        ;;
    *)
        echo "Expected enterprise, first or resume" >&2
        exit 2
        ;;
esac
