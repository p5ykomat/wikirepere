#!/bin/bash
set -euo pipefail
umask 077
revision="$1"
[[ "$revision" =~ ^[0-9a-f]{40}$ ]]
repo="$HOME/wikirepere-model-code"
mkdir -p "$repo"
if [ ! -d "$repo/.git" ]; then
    git -C "$repo" init -q
fi
git -C "$repo" fetch --no-tags --depth=1 https://github.com/p5ykomat/wikirepere.git "$revision"
test "$(git -C "$repo" rev-parse FETCH_HEAD)" = "$revision"
git -C "$repo" checkout --detach "$revision"
test -f "$repo/scripts/minilm-debian-packages.json"
if toolforge jobs show wikirepere-minilm >/dev/null 2>&1; then
    toolforge jobs restart wikirepere-minilm
else
    toolforge jobs run wikirepere-minilm --image python3.13 --mount=all --mem 1Gi --cpu 1 \
        --continuous --command "bash $repo/scripts/toolforge-minilm.sh"
fi
toolforge jobs show wikirepere-minilm
