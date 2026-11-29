"""M9 v1.2 (설계 §4.1·§4.3): VLI, 평활, 짧은 턴, 무게 세트, 맥락 신호, 상한, §6 종단 예시."""

import pytest

from app.domain.baseline import Prosody
from app.domain.checkin import CheckinAction, TurnView, decide_action
from app.domain.minimizers import CueFlags
from app.domain.mismatch import (
    LabeledF0Range,
    MismatchInputs,
    ShortCues,
    WeightSet,
    estimate_s_u,
    has_context_signal,
    is_short_turn,
    mismatch_score,
    select_weight_set,
    smooth_vli,
    vli_short,
    vli_turn,
)
from tests.unit.domain.design_rules import DESIGN_MISMATCH, DESIGN_RULES

RULES = DESIGN_MISMATCH  # 설계 §6 예시는 출발값 기준
MINIMIZER = CueFlags(minimizer=True, body_complaint=False, repeated_topic=False)
NO_FLAGS = CueFlags(False, False, False)


def inputs(vli: float | None, p_ser: float | None, ctx_neg: float, hidden: float | None,
           flags: CueFlags = MINIMIZER, p_nonneg: float = 0.80) -> MismatchInputs:
    return MismatchInputs(p_nonneg_text=p_nonneg, vli=vli, p_ser=p_ser, ctx_neg=ctx_neg, hidden_neg=hidden, flags=flags)


# §6 A "괜찮아!"(밝게)와 B "괜찮아…"(낮게)의 z 운율
Z_A = Prosody(response_delay=-0.2, pause_ratio=-0.4, speech_rate=0.3, loudness=0.5, f0=0.8, f0_range=1.0, strain=-0.3)
Z_B = Prosody(response_delay=1.8, pause_ratio=1.6, speech_rate=-0.9, loudness=-1.4, f0=-1.3, f0_range=-1.6, strain=1.5)


def test_vli_turn_matches_section6() -> None:
    assert vli_turn(Z_A, RULES.s_u_initial, RULES.vli_weights) == pytest.approx(-0.485)
    assert vli_turn(Z_B, RULES.s_u_initial, RULES.vli_weights) == pytest.approx(1.432)


def test_smooth_vli() -> None:
    assert smooth_vli(-0.485, [0.9], 0.6) == pytest.approx(0.069)
    assert smooth_vli(1.0, [9.0, 0.0, 2.0], 0.6) == pytest.approx(0.6 + 0.4 * 1.0)  # 최근 두 턴만
    assert smooth_vli(1.0, [], 0.6) == 1.0


def test_vli_short_signs() -> None:
    low = ShortCues(response_delay=1.0, duration=-1.0, final_lengthening=1.0, loudness=-1.0)
    assert vli_short(low, RULES.vli_short_weights) == pytest.approx(1.0)


def test_is_short_turn() -> None:
    assert is_short_turn(1.2) and not is_short_turn(1.5)


@pytest.mark.parametrize(
    ("has_ser", "has_ctx", "expected"),
    [(True, True, WeightSet.FULL), (False, True, WeightSet.NO_SER),
     (True, False, WeightSet.NO_CTX_MODEL), (False, False, WeightSet.MINIMAL)],
)
def test_select_weight_set(has_ser: bool, has_ctx: bool, expected: WeightSet) -> None:
    assert select_weight_set(has_ser, has_ctx) is expected


def test_context_signal_excludes_minimizer_alone() -> None:
    assert not has_context_signal(inputs(1.0, 0.5, 0.1, 0.2, MINIMIZER))
    assert has_context_signal(inputs(1.0, 0.5, 0.5, 0.2, MINIMIZER))
    assert has_context_signal(inputs(1.0, 0.5, 0.1, 0.2, CueFlags(False, True, False)))
    assert has_context_signal(inputs(1.0, 0.5, 0.1, 0.2, CueFlags(False, False, True)))


def test_precondition_text_must_be_nonnegative() -> None:
    assert mismatch_score(inputs(1.3, 0.48, 0.7, 0.71, p_nonneg=0.3)) is None


def test_cap_without_context() -> None:
    result = mismatch_score(inputs(3.0, 0.9, 0.0, 0.9))
    assert result is not None and result.m == pytest.approx(0.55) and result.capped


def test_missing_inputs_choose_sets() -> None:
    result = mismatch_score(inputs(1.0, None, 0.7, None))
    assert result is not None and result.weight_set is WeightSet.MINIMAL


# §6 종단 예시: (VLI, p_SER, ctx_neg, L) → M, 행동
SECTION6 = [
    ("A 밝게", smooth_vli(vli_turn(Z_A, -1.0, RULES.vli_weights), [0.9], 0.6), 0.08, 0.70, 0.08, 0.296,
     CheckinAction.ACCEPT),
    ("B 낮게", smooth_vli(vli_turn(Z_B, -1.0, RULES.vli_weights), [1.1], 0.6), 0.48, 0.70, 0.71, 0.910,
     CheckinAction.CONFIRM),
    ("존댓말 기준선 없음", None, 0.48, 0.70, 0.71, 0.572, CheckinAction.LEAVE_DOOR),
    ("C 맥락 없음", 1.45, 0.40, 0.05, 0.20, 0.547, CheckinAction.LEAVE_DOOR),
    ("D 목소리 평소", 0.0, 0.30, 0.70, 0.50, 0.458, CheckinAction.LEAVE_DOOR),
]


@pytest.mark.parametrize(("name", "vli", "p_ser", "ctx_neg", "hidden", "expected_m", "expected_action"), SECTION6)
def test_section6_examples(name: str, vli: float | None, p_ser: float, ctx_neg: float, hidden: float,
                           expected_m: float, expected_action: CheckinAction) -> None:
    result = mismatch_score(inputs(vli, p_ser, ctx_neg, hidden), RULES)
    assert result is not None
    assert result.m == pytest.approx(expected_m, abs=0.001), name
    assert result.m <= RULES.cap_no_context or ctx_neg >= RULES.ctx_neg_min
    view = TurnView(risk_level=0, score=result, vli=vli, z_f0=None)
    assert decide_action(view, RULES.tau_confirm, DESIGN_RULES) is expected_action, name


def test_estimate_s_u() -> None:
    few = [LabeledF0Range(1.0, 1)] * 5
    assert estimate_s_u(few) == RULES.s_u_initial
    positive = [LabeledF0Range(float(value), 1 if value > 0 else 0) for value in range(-15, 15)]
    assert estimate_s_u(positive) == 1.0
    noise = [LabeledF0Range(float(value % 3), value % 2) for value in range(30)]
    assert estimate_s_u(noise) == 0.0
