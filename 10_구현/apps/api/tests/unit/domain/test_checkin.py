"""§4.4 행동 표, 되묻기 억제, 세션 넘은 문턱, 개인 조정, 약한 정답."""

from dataclasses import replace

import pytest

from app.domain.checkin import (
    CheckinAction,
    CheckinState,
    FollowUp,
    TurnView,
    WeakLabel,
    confirm_threshold,
    decide_action,
    suppress,
    update_user_offset,
    weak_label,
)
from app.domain.mismatch import MismatchScore, WeightSet
from tests.unit.domain.design_rules import DESIGN_RULES

A = CheckinAction
TAU = 0.70


def view(m: float | None, risk: int = 0, vli: float | None = 0.0, z_f0: float | None = 0.0) -> TurnView:
    score = None if m is None else MismatchScore(m=m, weight_set=WeightSet.FULL, capped=False)
    return TurnView(risk_level=risk, score=score, vli=vli, z_f0=z_f0)


@pytest.mark.parametrize(
    ("turn", "expected"),
    [
        (view(0.95, risk=2), A.CRISIS),
        (view(0.70), A.CONFIRM),
        (view(0.69), A.LEAVE_DOOR),
        (view(0.45), A.LEAVE_DOOR),
        (view(0.44), A.ACCEPT),
        (view(None, vli=-0.8), A.ACKNOWLEDGE_STRENGTH),
        (view(None, vli=-0.5), A.NOT_APPLICABLE),
        (view(None, vli=None), A.NOT_APPLICABLE),
        (view(0.2, z_f0=1.2), A.LOG_ONLY),
    ],
)
def test_decide_action_table(turn: TurnView, expected: CheckinAction) -> None:
    assert decide_action(turn, TAU, DESIGN_RULES) is expected


OPEN = CheckinState(turns_since_last_confirm=9, confirms_in_last_10=0, session_denials=0,
                    sensitive_consent=True, in_safe_mode=False)


def state(**changes: int | bool) -> CheckinState:
    return replace(OPEN, **changes)


@pytest.mark.parametrize(
    ("action", "current", "expected"),
    [
        (A.CONFIRM, OPEN, A.CONFIRM),
        (A.CONFIRM, state(turns_since_last_confirm=4), A.LEAVE_DOOR),  # 직전 5턴 안
        (A.CONFIRM, state(turns_since_last_confirm=5), A.CONFIRM),
        (A.CONFIRM, state(confirms_in_last_10=2), A.LEAVE_DOOR),
        (A.CONFIRM, state(session_denials=2), A.ACCEPT),
        (A.LEAVE_DOOR, state(session_denials=2), A.ACCEPT),
        (A.CONFIRM, state(sensitive_consent=False), A.ACCEPT),
        (A.LEAVE_DOOR, state(in_safe_mode=True), A.ACCEPT),
        (A.CRISIS, state(in_safe_mode=True), A.CRISIS),
        (A.ACCEPT, state(session_denials=5), A.ACCEPT),
    ],
)
def test_suppress(action: CheckinAction, current: CheckinState, expected: CheckinAction) -> None:
    assert suppress(action, current) is expected


def test_confirm_threshold_cross_session_and_user_offset() -> None:
    assert confirm_threshold(0, 0.0, DESIGN_RULES) == pytest.approx(0.70)
    assert confirm_threshold(2, 0.0, DESIGN_RULES) == pytest.approx(0.80)
    assert confirm_threshold(1, 0.5, DESIGN_RULES) == pytest.approx(0.85)  # 개인 조정은 ±0.15로 자름
    assert confirm_threshold(2, -0.5, DESIGN_RULES) == pytest.approx(0.65)


def test_update_user_offset_direction_and_clamp() -> None:
    assert update_user_offset(0.0, WeakLabel(1, 1.0)) == pytest.approx(-0.02)
    assert update_user_offset(0.0, WeakLabel(0, 0.5)) == pytest.approx(0.01)
    assert update_user_offset(0.15, WeakLabel(0, 1.0)) == pytest.approx(0.15)


@pytest.mark.parametrize(
    ("follow", "expected"),
    [
        (FollowUp("응 사실 발표 때 너무 창피했어", 0.8, True, False), WeakLabel(1, 1.0)),
        (FollowUp("아니 괜찮아. 밥 먹었어?", 0.1, False, True), WeakLabel(0, 0.5)),
        (FollowUp("아니 괜찮아", 0.1, False, False), None),  # 화제를 안 바꾸면 버림
        (FollowUp("음", 0.6, True, False), None),  # 1어절은 버림
    ],
)
def test_weak_label(follow: FollowUp, expected: WeakLabel | None) -> None:
    assert weak_label(follow) == expected
