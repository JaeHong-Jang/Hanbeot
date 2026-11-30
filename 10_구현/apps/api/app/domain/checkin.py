"""확인 행동 결정·되묻기 억제·약한 정답 (파이프라인 설계 v1.2 §4.4).

표 하나 = 함수 하나.
- §4.4 조건 → 행동 표 → `decide_action`
- 되묻기 억제(세션 안) → `suppress`
- 세션 넘은 억제 + 개인 문턱 → `confirm_threshold`, `update_user_offset`
- 확인 뒤 응답 → 약한 정답 변환 → `weak_label`
문장은 Claude가 만든다. 여기서는 행동 종류만 정한다.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import NamedTuple

from app.domain.minimizers import is_short_denial
from app.domain.mismatch import MismatchScore
from app.domain.rules import Rules, get_rules

CRISIS_RISK_LEVEL = 2  # 위험 ≥ 2면 위기 흐름이 모든 것을 덮는다(§4.4 첫 줄)


class CheckinAction(StrEnum):
    """§4.4 행동."""

    CRISIS = "crisis"  # 고정 스크립트
    CONFIRM = "confirm"  # 반영 + 앞선 일 + 열린 초대 + 빠져나갈 길(한 번)
    LEAVE_DOOR = "leave_door"  # 라벨 없이 여지만
    ACCEPT = "accept"  # 말 그대로 받아들임
    ACKNOWLEDGE_STRENGTH = "acknowledge_strength"  # 말은 부정 + 목소리 밝음: 버티는 힘 인정
    LOG_ONLY = "log_only"  # 말은 긍정 + 높은 음높이: 행동 없음, 기록만
    NOT_APPLICABLE = "not_applicable"  # 말이 부정: 불일치 경로 아님(일반 공감 흐름)


@dataclass(frozen=True)
class TurnView:
    """행동 결정에 필요한 이번 턴 값."""

    risk_level: int  # 위기 분류기 0~3
    score: MismatchScore | None  # None = 말이 "괜찮다"는 쪽이 아님
    vli: float | None
    z_f0: float | None  # 평균 F0 z(기록용 판정)


@dataclass(frozen=True)
class CheckinState:
    """세션 안 억제 상태."""

    turns_since_last_confirm: int
    confirms_in_last_10: int  # 직전 10턴 안 확인 횟수
    session_denials: int  # 이번 세션에서 확인을 부정한 횟수
    sensitive_consent: bool
    in_safe_mode: bool


@dataclass(frozen=True)
class FollowUp:
    """확인 문장 다음 사용자 턴."""

    text: str
    p_neg_text: float
    continues_prior_event: bool  # 앞선 일(발표 등)로 이야기가 이어짐
    changed_topic: bool


class WeakLabel(NamedTuple):
    """개인용 약한 정답."""

    label: int  # 1 = 실제로 안 괜찮았음, 0 = 괜찮았음
    weight: float


def decide_action(view: TurnView, tau_confirm: float, rules: Rules | None = None) -> CheckinAction:
    """§4.4 조건 → 행동. tau_confirm은 `confirm_threshold`로 조정한 값."""
    active = (rules or get_rules()).mismatch
    if view.risk_level >= CRISIS_RISK_LEVEL:
        return CheckinAction.CRISIS
    if view.score is None:
        is_bright = view.vli is not None and view.vli <= active.bright_vli_max
        return CheckinAction.ACKNOWLEDGE_STRENGTH if is_bright else CheckinAction.NOT_APPLICABLE
    if view.score.m >= tau_confirm:
        return CheckinAction.CONFIRM
    if view.score.m >= active.tau_door:
        return CheckinAction.LEAVE_DOOR
    is_high_pitch = view.z_f0 is not None and view.z_f0 >= active.high_pitch_z
    return CheckinAction.LOG_ONLY if is_high_pitch else CheckinAction.ACCEPT


def suppress(action: CheckinAction, state: CheckinState, rules: Rules | None = None) -> CheckinAction:
    """세션 안 되묻기 억제. 확인·여지에만 적용한다.

    - 민감정보 동의 없음·안전 모드·세션 거절 기준 도달 → 받아들임(같은 추정을 다시 꺼내지 않음)
    - 직전 N턴 안에 확인했거나 10턴 상한 → 확인을 여지로 낮춤
    """
    active = rules or get_rules()
    if action not in (CheckinAction.CONFIRM, CheckinAction.LEAVE_DOOR):
        return action
    stopped = state.session_denials >= active.mismatch.session_denials_stop
    if not state.sensitive_consent or state.in_safe_mode or stopped:
        return CheckinAction.ACCEPT
    too_soon = state.turns_since_last_confirm < active.ser_min_turn_gap
    over_limit = state.confirms_in_last_10 >= active.mismatch.max_confirms_per_10
    if action is CheckinAction.CONFIRM and (too_soon or over_limit):
        return CheckinAction.LEAVE_DOOR
    return action


def after_turn(state: CheckinState, action: CheckinAction | None) -> CheckinState:
    """턴을 마친 뒤 억제 상태 갱신. 10턴 창은 근사: 마지막 확인에서 10턴이 지나면 횟수를 0으로."""
    if action is CheckinAction.CONFIRM:
        return replace(state, turns_since_last_confirm=0, confirms_in_last_10=state.confirms_in_last_10 + 1)
    since = state.turns_since_last_confirm + 1
    confirms = 0 if since >= 10 else state.confirms_in_last_10
    return replace(state, turns_since_last_confirm=since, confirms_in_last_10=confirms)


def clamp(value: float, limit: float) -> float:
    """[-limit, +limit]로 자른다."""
    return max(-limit, min(limit, value))


def confirm_threshold(refusals_last_session: int, user_offset: float, rules: Rules | None = None) -> float:
    """τ_확인 = 출발값 + (지난 세션 거절 ≥ N이면 step) + 개인 조정(±range)."""
    active = (rules or get_rules()).mismatch
    carried = active.cross_session_tau_step if refusals_last_session >= active.cross_session_refusals else 0.0
    return active.tau_confirm + carried + clamp(user_offset, active.user_tau_range)


def update_user_offset(offset: float, label: WeakLabel, rules: Rules | None = None) -> float:
    """개인 문턱 조정. 맞혔으면(1) 문턱을 낮추고, 틀렸으면(0) 올린다. ±range 안."""
    active = (rules or get_rules()).mismatch
    direction = -1.0 if label.label == 1 else 1.0
    return clamp(offset + direction * active.user_tau_step * label.weight, active.user_tau_range)


def weak_label(follow: FollowUp, rules: Rules | None = None) -> WeakLabel | None:
    """§4.4 확인 뒤 응답 → 약한 정답. 1(앞선 일로 이어지고 부정), 0(짧은 부정 + 화제 전환, 약하게), 나머지 버림."""
    active = (rules or get_rules()).mismatch
    word_count = len(follow.text.split())
    if (
        follow.continues_prior_event
        and word_count >= active.weak_label_min_words
        and follow.p_neg_text >= active.weak_label_p_neg_min
    ):
        return WeakLabel(label=1, weight=1.0)
    if is_short_denial(follow.text, active) and follow.changed_topic:
        return WeakLabel(label=0, weight=active.weak_label_zero_weight)
    return None
