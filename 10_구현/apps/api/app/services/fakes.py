"""테스트용 인메모리 가짜. 벤더 API 대신 어댑터를 이것으로 바꾼다 (코딩 규약 §6)."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field

from app.domain.voice_style import VoiceStyle
from app.services.base import RiskProbs, SerProbs, TextProbs


class FakeLLM:
    def __init__(self, chunks: list[str]) -> None:
        self._chunks = chunks

    async def stream(self, system: str, user_text: str) -> AsyncIterator[str]:
        for chunk in self._chunks:
            yield chunk


class FakeSTT:
    def __init__(self, texts: list[str]) -> None:
        self._texts = texts

    async def transcribe_stream(self, audio: AsyncIterator[bytes]) -> AsyncIterator[str]:
        for text in self._texts:
            yield text


@dataclass
class FakeTTS:
    """문장을 그대로 바이트로. 받은 스타일을 기록한다."""

    styles: list[VoiceStyle | None] = field(default_factory=list)

    async def synthesize(self, sentence: str, style: VoiceStyle | None = None, previous_text: str = "",
                         next_text: str = "") -> bytes:
        self.styles.append(style)
        return sentence.encode("utf-8")


@dataclass
class FakeStorage:
    transcripts: list[tuple[str, str]] = field(default_factory=list)  # (user_id, text)
    memories: dict[str, tuple[str, str, str]] = field(default_factory=dict)  # id → (user_id, state, text)

    async def save_transcript(self, user_id: str, session_id: str, text: str) -> None:
        self.transcripts.append((user_id, text))

    async def save_memory(self, user_id: str, block: str, state: str, text: str) -> str:
        memory_id = str(len(self.memories) + 1)
        self.memories[memory_id] = (user_id, state, text)
        return memory_id

    async def search_memories(self, user_id: str, query: str, top_k: int) -> list[str]:
        found = [t for (u, s, t) in self.memories.values() if u == user_id and s == "approved"]
        return found[:top_k]


@dataclass
class FakeSER:
    """고정 확률을 돌려주는 SER. probs가 None이면 '모델 없음'."""

    probs: SerProbs | None = None
    calls: int = 0

    def available(self) -> bool:
        return self.probs is not None

    def predict(self, wave: Sequence[float]) -> SerProbs | None:
        self.calls += 1
        return self.probs


@dataclass
class FakeTextAffect:
    """문장 → 고정 부정 확률. 사전에 없으면 None."""

    table: dict[str, float] = field(default_factory=dict)

    def p_neg(self, text: str) -> float | None:
        return self.table.get(text)

    def probs(self, text: str) -> TextProbs | None:
        p_neg = self.table.get(text)
        return None if p_neg is None else TextProbs(neg=p_neg, neu=0.0, pos=1.0 - p_neg)


@dataclass
class FakeCrisis:
    """고정 위험 확률. probs가 None이면 '분류기 없음'."""

    probs: RiskProbs | None = None

    def classify(self, context: Sequence[str], text: str) -> RiskProbs | None:
        return self.probs
