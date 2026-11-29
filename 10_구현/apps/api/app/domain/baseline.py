"""개인 기준선 M5 (파이프라인 설계 v1.2 §4.2).

- 말투(반말·존댓말)별로 운율 7개의 평균·분산·n만 둔다. SER 임베딩은 두지 않는다(목소리 지문 위험).
- 개인 값을 처음부터 믿지 않는다: μ = (n·μ_개인 + n0·μ_집단) / (n + n0), 분산도 같은 방식.
- 존댓말 발화가 하나도 없으면 존댓말 턴의 VLI를 쓰지 않는다. 혼합 말투도 존댓말처럼 다룬다(보수적).
- 세션 첫 N턴(`mismatch_warmup_turns`)은 갱신만 하고 판정에 쓰지 않는다.
저장(PG)은 services 쪽 일이고, 이 모듈은 값 계산만 한다.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, fields
from enum import StrEnum

VARIANCE_FLOOR = 1e-6  # 분산 0으로 나누기 방지


class SpeechLevel(StrEnum):
    """M4 말투 판별 결과."""

    BANMAL = "banmal"
    JONDAEMAL = "jondaemal"
    MIXED = "mixed"


@dataclass(frozen=True)
class Prosody:
    """턴 하나의 운율 7개(M2 출력). 단위는 M2가 정한다."""

    response_delay: float  # 한벗 재생 종료 → 사용자 발화 시작(초, 클라이언트 시각)
    pause_ratio: float  # 턴 안 쉼 비율
    speech_rate: float  # 음절/초
    loudness: float  # RMS dB
    f0: float  # F0 중앙값
    f0_range: float  # F0 폭(반음)
    strain: float  # 짜내는 소리 비율


@dataclass(frozen=True)
class LevelStats:
    """한 말투의 개인 누적 통계(Welford). m2 = 편차 제곱합."""

    n: int
    mean: Prosody
    m2: Prosody


@dataclass(frozen=True)
class Baseline:
    """수축 추정한 기준 평균·분산."""

    mean: Prosody
    var: Prosody


FEATURES: tuple[str, ...] = tuple(field.name for field in fields(Prosody))
ZERO = Prosody(**dict.fromkeys(FEATURES, 0.0))
EMPTY = LevelStats(n=0, mean=ZERO, m2=ZERO)


def _values(prosody: Prosody) -> dict[str, float]:
    return {name: getattr(prosody, name) for name in FEATURES}


def baseline_level(level: SpeechLevel) -> SpeechLevel:
    """기준선을 고를 말투. 혼합은 존댓말 기준선을 쓴다(존댓말은 낮고 평평해 오탐 쪽이 위험)."""
    return SpeechLevel.BANMAL if level is SpeechLevel.BANMAL else SpeechLevel.JONDAEMAL


def update_stats(stats: LevelStats, sample: Prosody) -> LevelStats:
    """Welford 갱신: 발화 하나를 더한 새 통계."""
    n = stats.n + 1
    old_mean, old_m2, values = _values(stats.mean), _values(stats.m2), _values(sample)
    new_mean = {name: old_mean[name] + (values[name] - old_mean[name]) / n for name in FEATURES}
    new_m2 = {
        name: old_m2[name] + (values[name] - old_mean[name]) * (values[name] - new_mean[name]) for name in FEATURES
    }
    return LevelStats(n=n, mean=Prosody(**new_mean), m2=Prosody(**new_m2))


def shrink(stats: LevelStats, population: Baseline, n0: int) -> Baseline:
    """개인·집단 수축 추정. 개인 분산은 n ≥ 2부터 쓰고, 그 전에는 집단 분산."""
    n = stats.n
    pop_mean, pop_var = _values(population.mean), _values(population.var)
    own_mean = _values(stats.mean)
    own_var = {name: value / (n - 1) for name, value in _values(stats.m2).items()} if n >= 2 else pop_var
    weight = n / (n + n0)
    mean = {name: weight * own_mean[name] + (1 - weight) * pop_mean[name] for name in FEATURES}
    var = {name: weight * own_var[name] + (1 - weight) * pop_var[name] for name in FEATURES}
    return Baseline(mean=Prosody(**mean), var=Prosody(**var))


def zscores(sample: Prosody, baseline: Baseline) -> Prosody:
    """기준선 대비 z 점수. 양수 = 평소보다 큼."""
    values, mean, var = _values(sample), _values(baseline.mean), _values(baseline.var)
    return Prosody(
        **{name: (values[name] - mean[name]) / math.sqrt(max(var[name], VARIANCE_FLOOR)) for name in FEATURES}
    )


def is_vli_enabled(level: SpeechLevel, stats_by_level: Mapping[SpeechLevel, LevelStats]) -> bool:
    """존댓말(·혼합) 턴인데 그 사용자의 존댓말 발화가 없으면 VLI를 쓰지 않는다(§4.2)."""
    if baseline_level(level) is SpeechLevel.BANMAL:
        return True
    return stats_by_level.get(SpeechLevel.JONDAEMAL, EMPTY).n > 0


def is_warmup(session_turn_idx: int, warmup_turns: int) -> bool:
    """세션 첫 warmup_turns턴인가(0-기반 턴 번호). 이때는 갱신만 하고 판정하지 않는다."""
    return session_turn_idx < warmup_turns
