"""M5 운율 원값 → M9 입력 z 점수 (설계 §4.1·§4.2). 순수 함수.

- 7개 운율(Prosody)은 말투별 개인 통계 + 집단 기준(rules `mismatch_population`)을 수축 추정해 z로 바꾼다.
- 짧은 턴 단서 중 길이·말끝 늘임은 개인 기준선을 저장하지 않으므로(운율 7개만 저장, D21) 집단 기준으로만 z를 낸다.
- 비어 있는 값(NaN: 유성음 없음, 첫 턴이라 응답 지연 없음)은 집단 평균으로 채운다(z = 0, 통계 갱신에도 쓰지 않음).
- 세션 첫 warmup 턴은 통계만 쌓고 z를 내지 않는다. 존댓말 기준선이 없으면 존댓말 턴의 VLI를 끈다.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, fields

from app.domain.baseline import (
    EMPTY,
    Baseline,
    LevelStats,
    Prosody,
    SpeechLevel,
    baseline_level,
    is_vli_enabled,
    is_warmup,
    shrink,
    update_stats,
    zscores,
)
from app.domain.mismatch import ShortCues
from app.domain.rules import MismatchRules, PopulationStat

FEATURES: tuple[str, ...] = tuple(field.name for field in fields(Prosody))


@dataclass(frozen=True)
class TurnProsody:
    """한 턴의 원값: 운율 7개(응답 지연 포함, NaN 허용) + 짧은 턴 단서 원값."""

    prosody: Prosody
    duration: float
    final_lengthening: float


@dataclass(frozen=True)
class TurnZ:
    """M9에 넘길 z. None = 그 입력을 쓰지 않음."""

    prosody_z: Prosody | None
    short_z: ShortCues | None
    z_f0: float | None


def population_baseline(population: Mapping[str, PopulationStat]) -> Baseline:
    """집단 기준 7개 → Baseline(분산 = 표준편차²)."""
    mean = {name: population[name].mean for name in FEATURES}
    var = {name: population[name].std ** 2 for name in FEATURES}
    return Baseline(mean=Prosody(**mean), var=Prosody(**var))


def fill_missing(sample: Prosody, population: Mapping[str, PopulationStat]) -> Prosody:
    """NaN을 집단 평균으로."""
    return Prosody(**{name: _filled(getattr(sample, name), population[name].mean) for name in FEATURES})


def _filled(value: float, default: float) -> float:
    return default if math.isnan(value) else value


def has_voice(sample: Prosody) -> bool:
    """유성음이 있어 통계 갱신에 쓸 만한가(F0가 있으면 나머지도 있다)."""
    return not math.isnan(sample.f0)


def population_z(value: float, stat: PopulationStat) -> float:
    if math.isnan(value) or stat.std <= 0:
        return 0.0
    return (value - stat.mean) / stat.std


def turn_z(raw: TurnProsody, level: SpeechLevel, stats: Mapping[SpeechLevel, LevelStats], turn_index: int,
           rules: MismatchRules) -> TurnZ:
    """이번 턴의 z. 통계 갱신은 `updated_stats`로 따로 한다(판정은 갱신 전 기준선으로)."""
    if is_warmup(turn_index, rules.warmup_turns):
        return TurnZ(prosody_z=None, short_z=None, z_f0=None)
    population = rules.population
    sample = fill_missing(raw.prosody, population)
    level_stats = stats.get(baseline_level(level), EMPTY)
    z = zscores(sample, shrink(level_stats, population_baseline(population), rules.baseline_n0))
    short = ShortCues(response_delay=z.response_delay,
                      duration=population_z(raw.duration, population["duration"]),
                      final_lengthening=population_z(raw.final_lengthening, population["final_lengthening"]),
                      loudness=z.loudness)
    vli_ok = is_vli_enabled(level, stats)
    return TurnZ(prosody_z=z if vli_ok else None, short_z=short if vli_ok else None, z_f0=z.f0)


def updated_stats(raw: TurnProsody, level: SpeechLevel, stats: Mapping[SpeechLevel, LevelStats],
                  rules: MismatchRules) -> dict[SpeechLevel, LevelStats]:
    """이번 턴을 말투별 통계에 더한 새 사전. 유성음이 없으면 그대로."""
    result = dict(stats)
    if not has_voice(raw.prosody):
        return result
    key = baseline_level(level)
    result[key] = update_stats(result.get(key, EMPTY), fill_missing(raw.prosody, rules.population))
    return result
