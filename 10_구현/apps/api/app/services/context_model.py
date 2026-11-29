"""M8 맥락 모델 무게 로더. 학습 산출물 JSON(11_실험 `mismatch.context --stage export`)을 읽어 domain에 넘긴다.

134로 학습한 무게는 git에 두지 않는다(NIA 질의 ③). 파일이 없으면 None → M9는 L 없는 무게 세트로 판정한다.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.domain.context_model import GruWeights


def weights_from_spec(spec: Mapping[str, Any]) -> GruWeights:
    """export JSON 사전 → GruWeights."""
    return GruWeights(
        weight_ih=tuple(tuple(float(v) for v in row) for row in spec["weight_ih"]),
        weight_hh=tuple(tuple(float(v) for v in row) for row in spec["weight_hh"]),
        bias_ih=tuple(float(v) for v in spec["bias_ih"]),
        bias_hh=tuple(float(v) for v in spec["bias_hh"]),
        out_weight=tuple(float(v) for v in spec["out_weight"]),
        out_bias=float(spec["out_bias"]),
    )


@lru_cache(maxsize=1)
def load_context_weights(path: str | None = None) -> GruWeights | None:
    """설정 `context_gru_path`의 무게. 없으면 None."""
    target = Path(path or get_settings().context_gru_path)
    if not target.is_file():
        return None
    return weights_from_spec(json.loads(target.read_text(encoding="utf-8")))
