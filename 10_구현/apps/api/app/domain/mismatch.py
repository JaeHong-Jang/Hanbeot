"""불일치 판정 M9 v1.2: "괜찮아…"인데 안 괜찮아 보이나 (파이프라인 설계 §4.1·§4.3).

표 하나 = 함수 하나.
- §4.1 VLI 식 → `vli_turn`, 평활 → `smooth_vli`, 짧은 턴 경로 → `vli_short`, `is_short_turn`
- §4.3 입력 가용 무게 세트 표 → `select_weight_set`
- §4.3 맥락 신호 정의 → `has_context_signal`
- §4.3 결합식 → `combiner_logit`, 전제·상한 포함 점수 → `mismatch_score`
- §4.2 s_u 학습 → `estimate_s_u`
행동 결정·되묻기 억제·약한 정답은 `checkin.py`.
모든 값은 `rules.yaml`의 `mismatch_*` 키(설계값, 134 calib-b에서 다시 배움).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import NamedTuple

from app.domain.baseline import Prosody
from app.domain.minimizers import CueFlags
from app.domain.rules import CombinerWeights, MismatchRules, VliShortWeights, VliWeights, get_rules

Z_95 = 1.96  # 정규 근사 95% 양측


class WeightSet(StrEnum):
    """§4.3 입력 가용 조합."""

    FULL = "full"  # SER·L 모두 턴 마감 전 도착
    NO_SER = "no_ser"  # 짧은 턴, SER 지연·판정보류
    NO_CTX_MODEL = "no_ctx_model"  # 맥락 모델 M8 미탑재·지연
    MINIMAL = "minimal"  # 둘 다 없음


@dataclass(frozen=True)
class ShortCues:
    """짧은 턴 단서의 z 점수(기준선 대비)."""

    response_delay: float
    duration: float
    final_lengthening: float  # 마지막 음절 길이
    loudness: float


@dataclass(frozen=True)
class MismatchInputs:
    """M9 입력 한 턴분. None = 그 입력이 없음."""

    p_nonneg_text: float  # M6: 말이 "괜찮다"는 쪽 확률
    vli: float | None  # 평활한 VLI(짧은 턴이면 VLI_short). None = VLI 끔(존댓말 기준선 없음·워밍업)
    p_ser: float | None  # 이번 턴 SER 보정 부정 확률. None = 짧은 턴·지연·판정보류
    ctx_neg: float  # 앞선 부정 사건 확률(M8, 초기에는 M6 최근 최댓값)
    hidden_neg: float | None  # 맥락 모델 L(과거 턴 목소리만 봄). None = M8 없음
    flags: CueFlags


class MismatchScore(NamedTuple):
    """M9 출력."""

    m: float  # 0~1
    weight_set: WeightSet
    capped: bool  # 맥락 신호가 없어 상한이 걸렸나


class LabeledF0Range(NamedTuple):
    """s_u 추정용: 확인한 턴의 z_F0폭과 개인 약한 정답(1/0)."""

    z_f0_range: float
    label: int


def vli_turn(z: Prosody, s_u: float, weights: VliWeights) -> float:
    """§4.1 VLI_t. 양수 = 평소보다 가라앉음. 속도·크기·F0는 낮을수록 가라앉음이라 부호를 뒤집는다."""
    return (
        weights.response_delay * z.response_delay
        + weights.pause_ratio * z.pause_ratio
        + weights.speech_rate * -z.speech_rate
        + weights.loudness * -z.loudness
        + weights.f0 * -z.f0
        + weights.f0_range * (s_u * z.f0_range)
        + weights.strain * z.strain
    )


def vli_short(z: ShortCues, weights: VliShortWeights) -> float:
    """§4.1 짧은 턴 VLI_short. 길이·크기는 짧을수록·작을수록 가라앉음. SER·F0 폭은 쓰지 않는다."""
    return (
        weights.response_delay * z.response_delay
        + weights.duration * -z.duration
        + weights.final_lengthening * z.final_lengthening
        + weights.loudness * -z.loudness
    )


def smooth_vli(current: float, previous: Sequence[float], current_weight: float) -> float:
    """§4.1 평활: current_weight·VLI_t + (1 − current_weight)·mean(직전 1~2턴). previous는 오래된 것부터."""
    recent = previous[-2:]  # 가장 최근 두 턴
    if not recent:
        return current
    return current_weight * current + (1 - current_weight) * (sum(recent) / len(recent))


def is_short_turn(duration_sec: float, rules: MismatchRules | None = None) -> bool:
    """1.5초(설계값) 미만 턴은 짧은 턴 경로."""
    active = rules or get_rules().mismatch
    return duration_sec < active.short_turn_sec


def select_weight_set(has_ser: bool, has_ctx_model: bool) -> WeightSet:
    """§4.3 입력 가용 조합 → 무게 세트."""
    if has_ser and has_ctx_model:
        return WeightSet.FULL
    if has_ctx_model:
        return WeightSet.NO_SER
    if has_ser:
        return WeightSet.NO_CTX_MODEL
    return WeightSet.MINIMAL


def has_context_signal(inputs: MismatchInputs, rules: MismatchRules | None = None) -> bool:
    """§4.3 맥락 신호 = ctx_neg ≥ 기준 또는 신체 호소 또는 반복 주제. 축소어만으로는 아니다."""
    active = rules or get_rules().mismatch
    return inputs.ctx_neg >= active.ctx_neg_min or inputs.flags.body_complaint or inputs.flags.repeated_topic


def combiner_logit(inputs: MismatchInputs, weights: CombinerWeights) -> float:
    """§4.3 x = w_v·VLI + w_s·p_SER + w_c·ctx + w_m·축소어 + w_b·신체 + w_vc·VLI·ctx + w_L·L + b. 없는 입력은 0."""
    vli = inputs.vli if inputs.vli is not None else 0.0
    p_ser = inputs.p_ser if inputs.p_ser is not None else 0.0
    hidden = inputs.hidden_neg if inputs.hidden_neg is not None else 0.0
    return (
        weights.w_v * vli
        + weights.w_s * p_ser
        + weights.w_c * inputs.ctx_neg
        + weights.w_m * float(inputs.flags.minimizer)
        + weights.w_b * float(inputs.flags.body_complaint)
        + weights.w_vc * vli * inputs.ctx_neg
        + weights.w_l * hidden
        + weights.b
    )


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def mismatch_score(inputs: MismatchInputs, rules: MismatchRules | None = None) -> MismatchScore | None:
    """§4.3 M. 말이 "괜찮다"는 쪽이 아니면 None(전제 불충족). 맥락 신호가 없으면 상한."""
    active = rules or get_rules().mismatch
    if inputs.p_nonneg_text < active.p_nonneg_min:
        return None
    weight_set = select_weight_set(inputs.p_ser is not None, inputs.hidden_neg is not None)
    raw = sigmoid(combiner_logit(inputs, active.weight_sets[weight_set.value]))
    if has_context_signal(inputs, active):
        return MismatchScore(m=raw, weight_set=weight_set, capped=False)
    return MismatchScore(m=min(raw, active.cap_no_context), weight_set=weight_set, capped=raw > active.cap_no_context)


def pearson(samples: Sequence[LabeledF0Range]) -> float:
    """z_F0폭과 정답의 피어슨 상관. 한쪽 분산이 0이면 0."""
    count = len(samples)
    mean_x = sum(sample.z_f0_range for sample in samples) / count
    mean_y = sum(sample.label for sample in samples) / count
    cov = sum((sample.z_f0_range - mean_x) * (sample.label - mean_y) for sample in samples)
    var_x = sum((sample.z_f0_range - mean_x) ** 2 for sample in samples)
    var_y = sum((sample.label - mean_y) ** 2 for sample in samples)
    if var_x == 0 or var_y == 0:
        return 0.0
    return cov / math.sqrt(var_x * var_y)


def estimate_s_u(samples: Sequence[LabeledF0Range], rules: MismatchRules | None = None) -> float:
    """§4.2 F0 폭 부호 s_u. 정답 수가 기준 미만이면 초기값, 상관 95% CI가 0을 넘지 못하면 0(항 끔)."""
    active = rules or get_rules().mismatch
    if len(samples) < max(active.s_u_min_labels, 4):  # Fisher 변환은 n ≥ 4가 필요
        return active.s_u_initial
    r = max(min(pearson(samples), 0.999999), -0.999999)
    z = math.atanh(r)
    half_width = Z_95 / math.sqrt(len(samples) - 3)
    if abs(z) <= half_width:
        return 0.0
    return 1.0 if r > 0 else -1.0
