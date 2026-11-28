#!/usr/bin/env bash
# api: ruff+mypy+pytest / ml: ruff+pytest / web: lint+typecheck (package.json 있을 때)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"          # 10_구현
REPO="$(cd "$ROOT/.." && pwd)"                       # 저장소 루트

echo "== apps/api =="
(cd "$ROOT/apps/api" && uv run ruff check . && uv run mypy app/domain && uv run pytest -q)

echo "== 11_실험/ml =="
(cd "$REPO/11_실험/ml" && uv run ruff check . && uv run pytest -q)

if [ -f "$ROOT/apps/web/package.json" ]; then
  echo "== apps/web =="
  (cd "$ROOT/apps/web" && npm run lint && npm run typecheck)
fi
echo "OK"
