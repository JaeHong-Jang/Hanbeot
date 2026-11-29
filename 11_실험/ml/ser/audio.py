"""manifest 행 → 16kHz mono float32 파형. 134 wav는 2채널(화자별), 16kHz PCM_16이다."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
from numpy.typing import NDArray

SAMPLE_RATE = 16000
REPO = Path(__file__).resolve().parents[3]


def read_segment(row: Mapping[str, Any], repo: Path = REPO, max_sec: float = 10.0) -> NDArray[np.float32]:
    """행의 audio_path·channel·start·end로 구간을 읽는다. max_sec보다 길면 앞부분만."""
    start = int(row["start"] * SAMPLE_RATE)
    stop = min(int(row["end"] * SAMPLE_RATE), start + int(max_sec * SAMPLE_RATE))
    frames, rate = sf.read(repo / row["audio_path"], start=start, stop=stop, dtype="float32", always_2d=True)
    if rate != SAMPLE_RATE:
        raise ValueError(f"샘플레이트 {rate} ≠ {SAMPLE_RATE}: {row['audio_path']}")
    return np.ascontiguousarray(frames[:, row["channel"]])
