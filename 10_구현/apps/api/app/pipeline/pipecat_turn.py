"""Pipecat 연결: 사용자 턴을 모아 `TurnRunner`를 돌리고 TTS 오디오 프레임을 내보낸다.

`voice_enabled`일 때만 import한다(pipecat는 voice extra 의존성). 설치 버전 pipecat-ai 1.15 API 기준.
흐름(앞뒤는 Pipecat 기본 부품): transport.input → Silero VAD + Smart Turn(사용자 시작·끝 프레임) → STT(전사 프레임)
  → **HanbeotTurnProcessor**(이 파일) → transport.output.
- 턴 경계: UserStartedSpeakingFrame ~ UserStoppedSpeakingFrame 사이의 InputAudioRawFrame을 모은다.
- 전사가 턴 끝보다 늦게 올 수 있다 → 끝 표시 + 전사가 모두 있을 때 실행한다.
- 모든 입력 프레임은 그대로 아래로 흘린다. 출력은 문장마다 TTSAudioRawFrame.
- TODO: 끼어들기(사용자가 말하면 재생 중단)와 실제로 재생된 부분만 기록하기(점검 #12), TTFA 이벤트 기록.
"""

from __future__ import annotations

from array import array

from pipecat.frames.frames import (
    Frame,
    InputAudioRawFrame,
    TranscriptionFrame,
    TTSAudioRawFrame,
    UserStartedSpeakingFrame,
    UserStoppedSpeakingFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from app.pipeline.turn import SessionMemory, TurnRunner, UserTurn
from app.services.typecast import wav_pcm


def pcm16_to_floats(pcm: bytes) -> list[float]:
    """16비트 little-endian PCM → -1~1 실수."""
    samples = array("h")
    samples.frombytes(pcm[: len(pcm) - len(pcm) % 2])
    return [value / 32768.0 for value in samples]


class HanbeotTurnProcessor(FrameProcessor):
    """한 사용자 턴 → TurnRunner → 문장별 오디오 프레임."""

    def __init__(self, runner: TurnRunner, memory: SessionMemory) -> None:
        super().__init__()
        self.runner = runner
        self.memory = memory
        self._audio = bytearray()
        self._texts: list[str] = []
        self._speaking = False
        self._ended = False
        self._sample_rate = 16000

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, UserStartedSpeakingFrame):
            self._audio, self._texts, self._speaking, self._ended = bytearray(), [], True, False
        elif isinstance(frame, InputAudioRawFrame) and self._speaking:
            self._audio += frame.audio
            self._sample_rate = frame.sample_rate
        elif isinstance(frame, TranscriptionFrame):
            self._texts.append(frame.text)
        elif isinstance(frame, UserStoppedSpeakingFrame):
            self._speaking, self._ended = False, True
        await self.push_frame(frame, direction)
        if self._ended and self._texts:
            await self._run_turn()

    async def _run_turn(self) -> None:
        text = " ".join(t.strip() for t in self._texts if t.strip())
        wave = pcm16_to_floats(bytes(self._audio)) if self._sample_rate == 16000 else []
        self._ended, self._texts, self._audio = False, [], bytearray()
        turn = UserTurn(wave=wave, text=text, in_response_position=bool(self.memory.last_reply))
        async for chunk in self.runner.run(turn, self.memory):
            pcm, rate = wav_pcm(chunk.audio)
            await self.push_frame(TTSAudioRawFrame(audio=pcm, sample_rate=rate, num_channels=1))
