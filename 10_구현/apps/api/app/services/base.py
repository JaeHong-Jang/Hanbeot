"""외부 서비스 인터페이스. 벤더 교체는 구현 하나만 바꾼다 (README 경계 규칙 2)."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from app.domain.voice_style import VoiceStyle


class LLMClient(Protocol):
    def stream(self, system: str, user_text: str) -> AsyncIterator[str]:
        """응답 텍스트 조각을 스트리밍한다. 첫 줄은 위험 태그."""
        ...


class STTClient(Protocol):
    def transcribe_stream(self, audio: AsyncIterator[bytes]) -> AsyncIterator[str]:
        """오디오 스트림 → partial/final 전사."""
        ...


class TTSClient(Protocol):
    async def synthesize(self, sentence: str, style: VoiceStyle | None = None, previous_text: str = "",
                         next_text: str = "") -> bytes:
        """문장 하나 → 오디오 바이트(WAV). style = M13 결정(없으면 엔진 기본)."""
        ...


class Storage(Protocol):
    async def save_transcript(self, user_id: str, session_id: str, text: str) -> None: ...

    async def save_memory(self, user_id: str, block: str, state: str, text: str) -> str:
        """기억 저장 후 id 반환."""
        ...

    async def search_memories(self, user_id: str, query: str, top_k: int) -> list[str]:
        """approved 기억만 검색한다 (설계서 5⑧)."""
        ...


@dataclass(frozen=True)
class SerProbs:
    """SER 3극성 보정 확률(11_실험 E001 라벨 순서 neg, neu, pos)."""

    neg: float
    neu: float
    pos: float


@dataclass(frozen=True)
class RiskProbs:
    """독립 위기 분류기(M15)의 위험 0~3 확률."""

    none: float  # 0 신호 없음
    distress: float  # 1 힘듦만
    implicit: float  # 2 암시
    explicit: float  # 3 명시·계획·자해


class CrisisClassifierClient(Protocol):
    def classify(self, context: Sequence[str], text: str) -> RiskProbs | None:
        """앞선 사용자 말과 이번 말 → 위험 확률. 미탑재·실패면 None."""
        ...


class SERClient(Protocol):
    def available(self) -> bool:
        """모델·의존성이 준비됐나."""
        ...

    def predict(self, wave: Sequence[float]) -> SerProbs | None:
        """16kHz mono 파형(≤ 10초) → 확률. 쓸 수 없으면 None."""
        ...


@dataclass(frozen=True)
class TextProbs:
    """M6 텍스트 3극성 확률(neg, neu, pos)."""

    neg: float
    neu: float
    pos: float


class TextAffectClient(Protocol):
    def p_neg(self, text: str) -> float | None:
        """M6 텍스트 부정 확률. 없으면 None(→ 불일치 판정 안 함)."""
        ...

    def probs(self, text: str) -> TextProbs | None:
        """3극성 확률(M8 직전 턴 특징용). 없으면 None."""
        ...
