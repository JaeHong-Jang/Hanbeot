"""턴 감정 판단: SER·텍스트 극성 어댑터를 부르고 domain `assess_turn`(M8 → M9 → 행동)에 넘긴다.

v1 `emotion.detect_mismatch`를 대신한다(2026-11-30).
텍스트 극성(M6, services/text_affect.py klue)이 없으면 판정하지 않는다.
Pipecat 연결은 TODO — context_builder가 `judge` 결과의 action으로 `<affect>` 서술을 만든다(설계 §4.5).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from app.domain.affect_turn import TurnAssessment, TurnSignals, assess_turn
from app.domain.baseline import Prosody
from app.domain.checkin import CheckinState
from app.domain.context_model import GruWeights, PastTurn
from app.domain.mismatch import ShortCues
from app.pipeline.processors.ser_lora import SAMPLE_RATE, SerLora
from app.services.base import TextAffectClient


@dataclass(frozen=True)
class TurnInput:
    """이번 사용자 턴: 파형(16kHz)·전사·M5 z 점수·위기 단계."""

    wave: Sequence[float]
    text: str
    in_response_position: bool
    prosody_z: Prosody | None
    short_z: ShortCues | None
    z_f0: float | None
    risk_level: int


@dataclass(frozen=True)
class TurnHistory:
    """세션 기억에서 꺼낸 직전 턴 정보(오래된 것부터)."""

    recent_p_neg_text: Sequence[float]
    past_turns: Sequence[PastTurn]
    previous_vli: Sequence[float]
    previous_negative_topics: Sequence[str]


class AffectJudge:
    """SER·M6 어댑터 + M8 무게를 들고 턴마다 판단한다."""

    def __init__(self, ser: SerLora, text_affect: TextAffectClient, gru: GruWeights | None) -> None:
        self.ser = ser
        self.text_affect = text_affect
        self.gru = gru

    def judge(self, turn: TurnInput, history: TurnHistory, state: CheckinState, tau_confirm: float,
              s_u: float) -> TurnAssessment | None:
        """판단 결과. 텍스트 극성이 없으면 None."""
        p_neg_text = self.text_affect.p_neg(turn.text)
        if p_neg_text is None:
            return None
        probs = self.ser.analyze(turn.wave)
        signals = TurnSignals(
            text=turn.text, duration_sec=len(turn.wave) / SAMPLE_RATE, in_response_position=turn.in_response_position,
            p_neg_text=p_neg_text, prosody_z=turn.prosody_z, short_z=turn.short_z,
            p_ser=probs.neg if probs is not None else None, z_f0=turn.z_f0, risk_level=turn.risk_level,
            recent_p_neg_text=history.recent_p_neg_text, past_turns=history.past_turns,
            previous_vli=history.previous_vli, previous_negative_topics=history.previous_negative_topics,
        )
        return assess_turn(signals, state, tau_confirm, s_u, self.gru)

    def process(self, frame: Any) -> Any:
        """Pipecat 프레임 통과(TODO)."""
        return frame
