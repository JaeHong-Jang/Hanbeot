"""Pipecat STT 프로세서: 오디오 프레임 → RTZR 스트리밍 → 전사 프레임.

- 세션 시작(StartFrame)에 연결을 열고 끝(End/Cancel)에 닫는다. 오디오는 계속 흘려보낸다(60초 무음 종료 방지).
- VAD가 말 끝을 알리면(VADUserStoppedSpeakingFrame) {"type":"Finalize"}를 보내 서버 끝점 검출을 기다리지 않는다.
  그 응답의 최종 결과는 TranscriptionFrame(finalized=True)로 낸다 → Smart Turn 전략이 바로 턴을 닫는다.
- 중간 결과는 InterimTranscriptionFrame. 지연(말 끝 → 최종 전사)만 기록하고 **전사 원문은 로그에 남기지 않는다**.
- voice_enabled일 때만 import한다(pipecat은 voice extra).
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable

import structlog
from pipecat.frames.frames import (
    CancelFrame,
    EndFrame,
    Frame,
    InputAudioRawFrame,
    InterimTranscriptionFrame,
    StartFrame,
    TranscriptionFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.utils.time import time_now_iso8601

from app.services.rtzr import RtzrSession, SttResult

log = structlog.get_logger()


class RtzrSttProcessor(FrameProcessor):
    """오디오를 RTZR에 보내고 전사 프레임을 아래로 내보낸다. 입력 프레임은 모두 그대로 흘린다."""

    def __init__(self, session_factory: Callable[[], RtzrSession], user_id: str = "user") -> None:
        super().__init__()
        self._session_factory = session_factory
        self._user_id = user_id
        self._session: RtzrSession | None = None
        self._receiver: asyncio.Task[None] | None = None
        self._stopped_at: float | None = None

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, StartFrame):
            await self.push_frame(frame, direction)
            await self._open()
            return
        if isinstance(frame, (EndFrame, CancelFrame)):
            await self._close()
        elif isinstance(frame, InputAudioRawFrame) and self._session is not None:
            await self._session.send_audio(frame.audio)
        elif isinstance(frame, VADUserStoppedSpeakingFrame) and self._session is not None:
            self._stopped_at = time.monotonic()
            await self._session.finalize()
        await self.push_frame(frame, direction)

    async def _open(self) -> None:
        self._session = self._session_factory()
        await self._session.open()
        self._receiver = self.create_task(self._receive(), name="rtzr_receive")

    async def _close(self) -> None:
        session, self._session = self._session, None
        if self._receiver is not None:
            await self.cancel_task(self._receiver)
            self._receiver = None
        if session is not None:
            await session.close()

    async def _receive(self) -> None:
        session = self._session
        if session is None:
            return
        async for result in session.results():
            await self._emit(result)

    async def _emit(self, result: SttResult) -> None:
        if not result.text:
            return
        if not result.final:
            await self.push_frame(InterimTranscriptionFrame(text=result.text, user_id=self._user_id,
                                                            timestamp=time_now_iso8601()))
            return
        if self._stopped_at is not None:
            log.info("stt_final_latency", ms=round((time.monotonic() - self._stopped_at) * 1000),
                     chars=len(result.text))
            self._stopped_at = None
        await self.push_frame(TranscriptionFrame(text=result.text, user_id=self._user_id,
                                                 timestamp=time_now_iso8601(), finalized=True))
