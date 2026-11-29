"""한 턴의 감정 판단 조립 (파이프라인 설계 v1.2 §2 한 턴의 흐름, M5 → M7 → M8 → M9 → §4.4).

순수 함수만 엮는다. 오디오·모델 호출(SER, 텍스트 극성, M8 무게 읽기)은 `pipeline/processors/affect_judge.py`가
services 어댑터로 하고, 그 결과 숫자만 여기에 넘긴다.
v1 `emotion.detect_mismatch`(라벨 + 0.6 문턱)를 대신한다(2026-11-30).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from app.domain.baseline import Prosody
from app.domain.checkin import CheckinAction, CheckinState, TurnView, decide_action, suppress
from app.domain.context_model import GruWeights, PastTurn, hidden_negative
from app.domain.minimizers import cue_flags
from app.domain.mismatch import (
    MismatchInputs,
    MismatchScore,
    ShortCues,
    is_short_turn,
    mismatch_score,
    smooth_vli,
    vli_short,
    vli_turn,
)
from app.domain.rules import Rules, get_rules


@dataclass(frozen=True)
class TurnSignals:
    """한 사용자 턴에서 모은 숫자. None = 그 입력이 없음(워밍업·기준선 없음·모델 없음)."""

    text: str
    duration_sec: float
    in_response_position: bool  # 한벗 말 바로 다음 턴
    p_neg_text: float  # M6: 이번 턴 텍스트 부정 확률
    prosody_z: Prosody | None  # M5 기준선 대비 z (긴 턴용)
    short_z: ShortCues | None  # 짧은 턴 단서 z
    p_ser: float | None  # 이번 턴 SER 보정 부정 확률(긴 턴만)
    z_f0: float | None
    risk_level: int  # 위기 분류기 0~3
    recent_p_neg_text: Sequence[float]  # 같은 사용자 직전 ≤10턴 텍스트 부정 확률 → ctx_neg
    past_turns: Sequence[PastTurn]  # M8 입력: 직전 ≤10턴(양쪽), 오래된 것부터
    previous_vli: Sequence[float]  # 평활용 직전 VLI, 오래된 것부터
    previous_negative_topics: Sequence[str]


@dataclass(frozen=True)
class TurnAssessment:
    """판단 결과. 사용자에게 보이는 말은 정책·Claude가 만든다(목소리를 증거로 들지 않음)."""

    action: CheckinAction
    score: MismatchScore | None
    vli: float | None
    hidden_neg: float | None


def turn_vli(signals: TurnSignals, s_u: float, rules: Rules) -> float | None:
    """긴 턴은 평활 VLI, 짧은 턴은 VLI_short. 기준선이 없으면 None."""
    active = rules.mismatch
    if is_short_turn(signals.duration_sec, active):
        return vli_short(signals.short_z, active.vli_short_weights) if signals.short_z is not None else None
    if signals.prosody_z is None:
        return None
    current = vli_turn(signals.prosody_z, s_u, active.vli_weights)
    return smooth_vli(current, signals.previous_vli, active.smooth_current)


def mismatch_inputs(signals: TurnSignals, vli: float | None, hidden: float | None, rules: Rules) -> MismatchInputs:
    """§4.3 입력 모으기. 짧은 턴은 SER을 쓰지 않는다. ctx_neg = 직전 텍스트 부정 최댓값(M8 v0 이전 정의)."""
    active = rules.mismatch
    short = is_short_turn(signals.duration_sec, active)
    flags = cue_flags(signals.text, signals.in_response_position, signals.previous_negative_topics, active)
    return MismatchInputs(
        p_nonneg_text=1.0 - signals.p_neg_text,
        vli=vli,
        p_ser=None if short else signals.p_ser,
        ctx_neg=max(signals.recent_p_neg_text, default=0.0),
        hidden_neg=hidden,
        flags=flags,
    )


def assess_turn(signals: TurnSignals, state: CheckinState, tau_confirm: float, s_u: float,
                gru: GruWeights | None, rules: Rules | None = None) -> TurnAssessment:
    """M8 → M9 → 행동 표 → 되묻기 억제. tau_confirm은 `checkin.confirm_threshold`로 조정한 값."""
    active = rules or get_rules()
    vli = turn_vli(signals, s_u, active)
    hidden = hidden_negative(signals.past_turns, gru) if gru is not None else None
    score = mismatch_score(mismatch_inputs(signals, vli, hidden, active), active.mismatch)
    view = TurnView(risk_level=signals.risk_level, score=score, vli=vli, z_f0=signals.z_f0)
    action = suppress(decide_action(view, tau_confirm, active), state, active)
    return TurnAssessment(action=action, score=score, vli=vli, hidden_neg=hidden)
