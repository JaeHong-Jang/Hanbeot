"""운율 원값 → z: 워밍업, 결측 채움, 존댓말 기준선, 통계 갱신."""

import math

from app.domain.baseline import Prosody, SpeechLevel
from app.domain.prosody_z import TurnProsody, population_baseline, turn_z, updated_stats
from app.domain.rules import get_rules

RULES = get_rules().mismatch
POP = RULES.population


def mean_sample() -> Prosody:
    return Prosody(**{name: POP[name].mean for name in ("response_delay", "pause_ratio", "speech_rate", "loudness",
                                                           "f0", "f0_range", "strain")})


def test_population_baseline_var_is_std_squared() -> None:
    base = population_baseline(POP)
    assert math.isclose(base.var.f0, POP["f0"].std ** 2)


def test_warmup_gives_no_z() -> None:
    raw = TurnProsody(mean_sample(), 2.0, 0.3)
    assert turn_z(raw, SpeechLevel.BANMAL, {}, 0, RULES).prosody_z is None


def test_population_mean_turn_has_zero_z_and_nan_filled() -> None:
    sample = mean_sample()
    raw = TurnProsody(Prosody(**{**sample.__dict__, "response_delay": math.nan}), POP["duration"].mean,
                      POP["final_lengthening"].mean)
    result = turn_z(raw, SpeechLevel.BANMAL, {}, 10, RULES)
    assert result.prosody_z is not None and result.short_z is not None
    assert abs(result.prosody_z.response_delay) < 1e-9 and abs(result.prosody_z.f0) < 1e-9
    assert abs(result.short_z.duration) < 1e-9


def test_slower_quieter_turn_has_expected_signs() -> None:
    sample = mean_sample()
    slow = Prosody(**{**sample.__dict__, "response_delay": sample.response_delay + 2 * POP["response_delay"].std,
                      "loudness": sample.loudness - POP["loudness"].std})
    result = turn_z(TurnProsody(slow, 3.0, 0.3), SpeechLevel.BANMAL, {}, 10, RULES)
    assert result.prosody_z is not None
    assert result.prosody_z.response_delay > 1.5 and result.prosody_z.loudness < -0.5


def test_jondaemal_without_history_disables_vli_but_keeps_f0() -> None:
    result = turn_z(TurnProsody(mean_sample(), 2.0, 0.3), SpeechLevel.JONDAEMAL, {}, 10, RULES)
    assert result.prosody_z is None and result.short_z is None and result.z_f0 is not None


def test_updated_stats_skips_unvoiced_turns() -> None:
    voiced = updated_stats(TurnProsody(mean_sample(), 2.0, 0.3), SpeechLevel.BANMAL, {}, RULES)
    assert voiced[SpeechLevel.BANMAL].n == 1
    silent = Prosody(**{**mean_sample().__dict__, "f0": math.nan})
    assert updated_stats(TurnProsody(silent, 0.1, math.nan), SpeechLevel.BANMAL, {}, RULES) == {}
