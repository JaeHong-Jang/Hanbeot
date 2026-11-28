# hanbeot-ml

모델 실험·평가. `10_구현/apps/api`를 import하지 않는다 (README 경계 규칙 3). 공유는 `09_데이터/schemas`와 `common/metrics.py`뿐.

```
uv sync --group dev                 # 평가·테스트만
uv sync --extra train               # GPU 학습까지 (torch 2.15 + CUDA 13.2, transformers, peft, soundfile, parselmouth)
uv run pytest -q
uv run python -m ser.evaluate --manifest ../../09_데이터/processed/<set>/manifest.jsonl.gz --split test
uv run python -m latency.ttfa turn_events.jsonl
```

수치 목표(UA, TTFA 등)는 테스트가 아니라 이 평가 스크립트가 보고한다. 테스트는 "정의대로 계산되는가"만 본다.

## GPU 환경 (2026-11-28 확인)

- RTX 5080 16GB(sm_120), 드라이버 610.88(CUDA 13.3까지). torch는 `pytorch-cu132` 색인에서만 받는다(`pyproject.toml`의 `[tool.uv.sources]`).
- WSL에서 `nvidia-smi`는 `/usr/lib/wsl/lib/nvidia-smi`. `torch.cuda.is_available()` True, bf16 행렬곱 확인.
- torchaudio는 유지보수 중단이라 쓰지 않는다. 음성은 `soundfile`로 읽는다(134는 이미 16kHz).
- AI Hub 134 manifest v1(4,478,263행)은 `09_데이터/schemas/manifest.schema.json` 전수 검증 통과.
