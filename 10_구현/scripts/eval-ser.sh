#!/usr/bin/env bash
# 사용: 10_구현/scripts/eval-ser.sh 09_데이터/processed/<set>/manifest.jsonl [split]  (경로는 저장소 루트 기준)
set -euo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
MANIFEST="${1:?manifest.jsonl 경로를 주세요}"
SPLIT="${2:-test}"
cd "$REPO/11_실험/ml" && uv run python -m ser.evaluate --manifest "$REPO/$MANIFEST" --split "$SPLIT"
