"""턴 종료 오디오 → SER 3극성 보정 확률 (민감정보 동의 시만, 원음 저장 없음).

Whisper-large-v3 + LoRA(E001). 1.5초 미만 턴은 SER을 쓰지 않는다(설계 v1.2 §4.1 짧은 턴 경로).
Pipecat FrameProcessor 연결은 voice 의존성 설치 후(TODO) — 지금은 `analyze`를 직접 부른다.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from app.domain.mismatch import is_short_turn
from app.services.base import SERClient, SerProbs

SAMPLE_RATE = 16000


class SerLora:
    """SER 어댑터를 감싸 짧은 턴 규칙을 건다."""

    def __init__(self, client: SERClient) -> None:
        self.client = client

    def analyze(self, wave: Sequence[float], sample_rate: int = SAMPLE_RATE) -> SerProbs | None:
        """턴 파형 → 확률. 짧은 턴·모델 없음이면 None."""
        if sample_rate != SAMPLE_RATE:
            raise ValueError(f"SER은 {SAMPLE_RATE}Hz만 받는다: {sample_rate}")
        if is_short_turn(len(wave) / sample_rate):
            return None
        return self.client.predict(wave)

    def process(self, frame: Any) -> Any:
        """Pipecat 프레임 통과(TODO: 턴 종료 오디오 프레임에서 analyze 호출)."""
        return frame
