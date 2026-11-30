"""Pipecat 프로세서: 턴 시작~끝 오디오와 전사를 모아 TurnRunner를 돌리고 TTS 오디오 프레임을 낸다."""

import io
import wave

import pytest

pytest.importorskip("pipecat")

from pipecat.frames.frames import (  # noqa: E402
    InputAudioRawFrame,
    TranscriptionFrame,
    TTSAudioRawFrame,
    UserStartedSpeakingFrame,
    UserStoppedSpeakingFrame,
)
from pipecat.tests.utils import run_test  # noqa: E402

from app.domain.checkin import CheckinState  # noqa: E402
from app.domain.modes import Mode  # noqa: E402
from app.domain.voice_style import VoiceStyle  # noqa: E402
from app.pipeline.pipecat_turn import HanbeotTurnProcessor, pcm16_to_floats  # noqa: E402
from app.pipeline.turn import SessionMemory, TurnDeps, TurnRunner  # noqa: E402
from app.services.fakes import FakeCrisis, FakeLLM, FakeTextAffect  # noqa: E402


class WavTTS:
    async def synthesize(self, sentence: str, style: VoiceStyle | None = None, previous_text: str = "",
                         next_text: str = "") -> bytes:
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as writer:
            writer.setnchannels(1)
            writer.setsampwidth(2)
            writer.setframerate(24000)
            writer.writeframes(b"\x00\x00" * 10)
        return buffer.getvalue()


def test_pcm16_to_floats() -> None:
    assert pcm16_to_floats(b"\x00\x40\x00\xc0") == [0.5, -0.5]


async def test_turn_end_with_transcript_emits_tts_audio() -> None:
    deps = TurnDeps(llm=FakeLLM(["<risk>L0</risk>\n다행이다. 들려줘서 고마워."]), tts=WavTTS(),
                    text_affect=FakeTextAffect({}), crisis=FakeCrisis(None), ser=None, gru=None,
                    system_template="{mode}")
    memory = SessionMemory(mode=Mode.LISTEN, checkin=CheckinState(99, 0, 0, True, False))
    processor = HanbeotTurnProcessor(TurnRunner(deps), memory)
    frames = [
        UserStartedSpeakingFrame(),
        InputAudioRawFrame(audio=b"\x00\x00" * 160, sample_rate=16000, num_channels=1),
        UserStoppedSpeakingFrame(),
        TranscriptionFrame(text="괜찮아!", user_id="u", timestamp="0", finalized=True),
    ]
    down, _ = await run_test(processor, frames_to_send=frames)
    audio = [f for f in down if isinstance(f, TTSAudioRawFrame)]
    assert len(audio) == 2 and audio[0].sample_rate == 24000
    assert memory.user_texts == ["괜찮아!"]


async def test_response_delay_from_bot_stop_to_user_start() -> None:
    import asyncio

    from pipecat.frames.frames import BotStoppedSpeakingFrame
    from pipecat.tests.utils import SleepFrame

    seen: list[float | None] = []

    class RecordingRunner(TurnRunner):
        async def run(self, turn, memory):  # type: ignore[no-untyped-def, override]
            seen.append(turn.response_delay)
            return
            yield  # pragma: no cover

    deps = TurnDeps(llm=FakeLLM([]), tts=WavTTS(), text_affect=FakeTextAffect({}), crisis=FakeCrisis(None),
                    ser=None, gru=None, system_template="{mode}")
    memory = SessionMemory(mode=Mode.LISTEN, checkin=CheckinState(99, 0, 0, True, False))
    processor = HanbeotTurnProcessor(RecordingRunner(deps), memory)
    frames = [
        BotStoppedSpeakingFrame(),
        SleepFrame(sleep=0.2),
        UserStartedSpeakingFrame(),
        UserStoppedSpeakingFrame(),
        TranscriptionFrame(text="응", user_id="u", timestamp="0", finalized=True),
    ]
    await run_test(processor, frames_to_send=frames)
    await asyncio.sleep(0)
    assert len(seen) == 1 and seen[0] is not None and 0.15 < seen[0] < 1.0
