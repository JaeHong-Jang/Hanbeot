"""rules.yaml을 한 번 읽어 불변 객체로 제공한다.

설계서 5④-2, 5⑨-1, 5⑪의 임시 운영 기준과 11/9 회의 미확정 항목의 값을 담는다.
불일치 판정 M9 v1.2 값(`mismatch_*` 키, 파이프라인 설계 §4)은 `Rules.mismatch` 하나로 묶는다.
파일 읽기는 import 시점이 아니라 첫 `get_rules()` 호출 때 한 번만 일어난다.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, NamedTuple

import yaml

RULES_PATH = Path(__file__).with_name("rules.yaml")

MISMATCH_PREFIX = "mismatch_"


@dataclass(frozen=True)
class VliWeights:
    """VLI_t 무게(설계 §4.1). 부호는 mismatch.vli_turn이 붙인다."""

    response_delay: float
    pause_ratio: float
    speech_rate: float
    loudness: float
    f0: float
    f0_range: float
    strain: float


@dataclass(frozen=True)
class VliShortWeights:
    """1.5초 미만 턴의 VLI_short 무게(설계 §4.1 짧은 턴 경로)."""

    response_delay: float
    duration: float
    final_lengthening: float
    loudness: float


@dataclass(frozen=True)
class CombinerWeights:
    """M9 로지스틱 결합기 무게 한 세트(설계 §4.3)."""

    w_v: float  # VLI
    w_s: float  # 이번 턴 SER 부정 확률
    w_c: float  # 앞선 부정 사건 ctx_neg
    w_m: float  # 축소어
    w_b: float  # 신체 호소
    w_vc: float  # VLI × ctx_neg
    w_l: float  # 맥락 모델 숨은 부정 확률 L
    b: float


class PopulationStat(NamedTuple):
    """집단 기준 한 특징: 평균과 표준편차."""

    mean: float
    std: float


@dataclass(frozen=True)
class MismatchRules:
    """M9 v1.2 값. yaml의 `mismatch_` 접두어를 뗀 이름."""

    p_nonneg_min: float
    ctx_neg_min: float
    cap_no_context: float
    tau_confirm: float
    tau_door: float
    short_turn_sec: float
    smooth_current: float
    baseline_n0: int
    warmup_turns: int
    s_u_initial: float
    bright_vli_max: float
    high_pitch_z: float
    max_confirms_per_10: int
    session_denials_stop: int
    cross_session_refusals: int
    cross_session_tau_step: float
    user_tau_range: float
    user_tau_step: float
    weak_label_zero_weight: float
    weak_label_min_words: int
    weak_label_p_neg_min: float
    s_u_min_labels: int
    vli_weights: VliWeights
    vli_short_weights: VliShortWeights
    weight_sets: Mapping[str, CombinerWeights]  # full | no_ser | no_ctx_model | minimal
    minimizer_words: tuple[str, ...]
    body_complaint_words: tuple[str, ...]
    denial_phrases: tuple[str, ...]
    population: Mapping[str, PopulationStat] = field(default_factory=dict)  # M5 집단 기준(평균, 표준편차)


@dataclass(frozen=True)
class Rules:
    """domain이 쓰는 모든 조정 가능 값."""

    ser_score_threshold: float
    ser_min_turn_gap: int
    context_window_turns: int
    usage_daily_minutes: int
    usage_weekly_days: int
    affect_ttl_days: int
    label_scheme: str
    label_map: dict[str, str | None]
    crisis_l2_text_points: float
    crisis_l2_voice_points: float
    crisis_l2_notice_every: float
    crisis_l2_notice_max: int
    crisis_release_clean_turns: int
    crisis_keywords: tuple[str, ...]
    crisis_combine_rule: str
    crisis_classifier_l1_min: float
    crisis_classifier_l2_min: float
    voice_styles: dict[str, dict[str, float]]
    voice_style_confidence_min: float
    mismatch: MismatchRules


def is_m9_key(key: str) -> bool:
    """M9 v1.2 키인가."""
    return key.startswith(MISMATCH_PREFIX)


def parse_mismatch(raw: Mapping[str, Any]) -> MismatchRules:
    """`mismatch_*` 키를 MismatchRules로. 키가 빠지거나 남으면 TypeError."""
    values = {key.removeprefix(MISMATCH_PREFIX): value for key, value in raw.items() if is_m9_key(key)}
    return MismatchRules(
        **{
            **values,
            "vli_weights": VliWeights(**values["vli_weights"]),
            "vli_short_weights": VliShortWeights(**values["vli_short_weights"]),
            "weight_sets": {name: CombinerWeights(**weights) for name, weights in values["weight_sets"].items()},
            "minimizer_words": tuple(values["minimizer_words"]),
            "body_complaint_words": tuple(values["body_complaint_words"]),
            "denial_phrases": tuple(values["denial_phrases"]),
            "population": {name: PopulationStat(*stat) for name, stat in values.get("population", {}).items()},
        }
    )


def parse_rules(raw: dict[str, Any]) -> Rules:
    """yaml에서 읽은 dict를 Rules로 바꾼다. 필드가 없으면 TypeError."""
    top_level = {key: value for key, value in raw.items() if not is_m9_key(key)}
    return Rules(
        **{
            **top_level,
            "crisis_keywords": tuple(raw["crisis_keywords"]),
            "mismatch": parse_mismatch(raw),
        }
    )


@lru_cache(maxsize=1)
def get_rules() -> Rules:
    """rules.yaml을 한 번만 읽어 캐시한다."""
    with RULES_PATH.open(encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)
    return parse_rules(raw)
