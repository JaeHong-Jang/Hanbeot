"""외부 코퍼스 공통: manifest 쓰기·읽기, wav 길이, 16kHz mono 변환.

manifest는 `09_데이터/schemas/manifest.schema.json` 형식이다. 외부 코퍼스 행에는 평가용 필드를 더 둔다.
- `fold`: 교차검증 묶음(KEMDy19는 화자, KEMDy20은 세션). 같은 묶음은 학습·시험에 함께 들어가지 않는다.
- `ext_split`: 코퍼스 공식 분할 이름(MSP-Podcast의 Train/Development/Test1 등). `split`은 스키마 값으로 옮긴 것.
"""

from __future__ import annotations

import gzip
import json
from collections.abc import Iterable, Mapping
from math import gcd
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf  # type: ignore[import-untyped]
from numpy.typing import NDArray

REPO = Path(__file__).resolve().parents[3]
RAW = REPO / "09_데이터" / "raw" / "sensitive"
INTERIM = REPO / "09_데이터" / "interim"
SAMPLE_RATE = 16000


def rel(path: Path) -> str:
    """저장소 루트 기준 경로(manifest audio_path 규칙). 심볼릭 링크는 따라가지 않는다(raw가 다른 디스크여도 됨)."""
    return str(path.absolute().relative_to(REPO.absolute()))


def wav_seconds(path: Path) -> float:
    info = sf.info(str(path))
    return float(info.frames / info.samplerate)


def needs_resample(path: Path) -> bool:
    info = sf.info(str(path))
    return bool(info.samplerate != SAMPLE_RATE or info.channels != 1)


def to_16k_mono(wave: NDArray[np.float32], rate: int) -> NDArray[np.float32]:
    """채널 평균 → 정수비 다상 리샘플(scipy). 이미 16kHz면 그대로."""
    from scipy.signal import resample_poly  # type: ignore[import-untyped]

    mono = wave.mean(axis=1) if wave.ndim == 2 else wave
    if rate == SAMPLE_RATE:
        return mono.astype(np.float32)
    divisor = gcd(SAMPLE_RATE, rate)
    return resample_poly(mono, SAMPLE_RATE // divisor, rate // divisor).astype(np.float32)


def convert_wav(src: Path, dst: Path) -> Path:
    """src를 16kHz mono PCM_16으로 dst에 쓴다(이미 있으면 건너뜀)."""
    if not dst.exists():
        wave, rate = sf.read(str(src), dtype="float32", always_2d=True)
        dst.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(dst), to_16k_mono(wave, rate), SAMPLE_RATE, subtype="PCM_16")
    return dst


def audio_fields(path: Path) -> dict[str, Any]:
    """전체 파일 한 개 = 한 구간. ser.audio.read_segment가 읽는 필드."""
    return {"audio_path": rel(path), "channel": 0, "start": 0.0, "end": round(wav_seconds(path), 3)}


def write_manifest(path: Path, rows: Iterable[Mapping[str, Any]]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            count += 1
    return count


def read_manifest(path: Path) -> list[dict[str, Any]]:
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle]


def read_text(path: Path) -> str:
    """전사 txt. 한국어 코퍼스는 utf-8이 아니면 cp949."""
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "cp949"):
        try:
            return raw.decode(encoding).strip()
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace").strip()
