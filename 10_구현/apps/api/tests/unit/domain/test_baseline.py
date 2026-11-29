"""개인 기준선 M5 (설계 §4.2): 수축 추정, z 점수, 존댓말 VLI 끔, 워밍업."""

import pytest

from app.domain.baseline import (
    EMPTY,
    Baseline,
    LevelStats,
    Prosody,
    SpeechLevel,
    is_vli_enabled,
    is_warmup,
    shrink,
    update_stats,
    zscores,
)


def flat(value: float) -> Prosody:
    return Prosody(value, value, value, value, value, value, value)


POPULATION = Baseline(mean=flat(0.0), var=flat(4.0))


def stats_of(*values: float) -> LevelStats:
    stats = EMPTY
    for value in values:
        stats = update_stats(stats, flat(value))
    return stats


def test_update_stats_welford_mean_and_m2() -> None:
    stats = stats_of(1.0, 3.0)
    assert stats.n == 2
    assert stats.mean.f0 == pytest.approx(2.0)
    assert stats.m2.f0 == pytest.approx(2.0)  # 편차 제곱합 1 + 1


def test_shrink_with_no_own_data_is_population() -> None:
    assert shrink(EMPTY, POPULATION, n0=10) == POPULATION


def test_shrink_weights_own_by_n_over_n_plus_n0() -> None:
    stats = stats_of(*([2.0, 4.0] * 5))  # n=10, 평균 3, 표본분산 10/9
    result = shrink(stats, POPULATION, n0=10)
    assert result.mean.loudness == pytest.approx(0.5 * 3.0 + 0.5 * 0.0)
    assert result.var.loudness == pytest.approx(0.5 * (10 / 9) + 0.5 * 4.0)


def test_shrink_single_sample_uses_population_variance() -> None:
    result = shrink(stats_of(5.0), POPULATION, n0=10)
    assert result.var.f0 == pytest.approx(4.0)
    assert result.mean.f0 == pytest.approx(5.0 / 11)


def test_zscores() -> None:
    z = zscores(flat(3.0), Baseline(mean=flat(1.0), var=flat(4.0)))
    assert z.speech_rate == pytest.approx(1.0)


def test_zscores_zero_variance_is_finite() -> None:
    z = zscores(flat(1.0), Baseline(mean=flat(0.0), var=flat(0.0)))
    assert z.f0 > 0 and z.f0 < float("inf")


@pytest.mark.parametrize(
    ("level", "has_jondaemal", "expected"),
    [
        (SpeechLevel.BANMAL, False, True),
        (SpeechLevel.JONDAEMAL, False, False),
        (SpeechLevel.JONDAEMAL, True, True),
        (SpeechLevel.MIXED, False, False),
        (SpeechLevel.MIXED, True, True),
    ],
)
def test_is_vli_enabled(level: SpeechLevel, has_jondaemal: bool, expected: bool) -> None:
    stats = {SpeechLevel.JONDAEMAL: stats_of(1.0)} if has_jondaemal else {}
    assert is_vli_enabled(level, stats) is expected


def test_is_warmup_first_three_turns() -> None:
    assert [is_warmup(turn_idx, 3) for turn_idx in range(5)] == [True, True, True, False, False]
