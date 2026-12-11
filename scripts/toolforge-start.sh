#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
umask 077
export PYTHONPATH="$PWD/backend"
export WIKIREPERE_WORKER=external
data_dir="${WIKIREPERE_DATA_DIR:-${TOOL_DATA_DIR:?Mount Toolforge shared storage or set WIKIREPERE_DATA_DIR}}"
export WIKIREPERE_TASK_DIR="$data_dir/wikirepere-tasks"
export WIKIREPERE_SEMANTIC_DIR="$data_dir/wikirepere-semantic"
export WIKIREPERE_LIVE_FILE="$data_dir/wikirepere-live/feed.json"
export WIKIREPERE_CITE_UNSEEN_CACHE="$data_dir/wikirepere-cache/cite_unseen.json"
export WIKIREPERE_SOURCES_FILE="$data_dir/wikirepere-cache/public-sources.json"
export WIKIPEDIA_USER_AGENT="${WIKIPEDIA_USER_AGENT:-WikiRepere/1.0 (https://gitlab.wikimedia.org/toolforge-repos/wikirepere)}"

case "${1:-}" in
  web) exec python -m uvicorn wikimetron.api.toolforge:app --host 0.0.0.0 --port "${PORT:-8000}" --no-access-log ;;
  worker) exec python -m wikimetron.api.worker ;;
  live) exec python -m wikimetron.live ;;
  sources) exec python -m wikimetron.public_sources ;;
  *) exit 2 ;;
esac
