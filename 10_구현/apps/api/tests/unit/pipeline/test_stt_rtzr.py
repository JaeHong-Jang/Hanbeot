"""RTZR STT 프로세서: 오디오는 보내고, VAD 끝에 Finalize, 최종 결과는 finalized 전사 프레임."""

import asyncio
import json

import pytest

pytest.importorskip("pipecat")

from pipecat.frames.frames import (  # noqa: E402
    InputAudioRawFrame,
    InterimTranscriptionFrame,
    TranscriptionFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.tests.utils import SleepFrame, run_test  # noqa: E402

from app.pipeline.processors.stt_rtzr import RtzrSttProcessor  # noqa: E402
from app.services.rtzr import FINALIZE, RtzrAuth, RtzrSession  # noqa: E402


class FakeWs:
    def __init__(self) -> None:
        self.sent: list[str | bytes] = []
        self.inbox: asyncio.Queue[str | None] = asyncio.Queue()

    async def send(self, message: str | bytes) -> None:
        self.sent.append(message)
        if message == FINALIZE:
            await self.inbox.put(json.dumps({"final": False, "alternatives": [{"text": "음 괜"}]}))
            await self.inbox.put(json.dumps({"final": True, "duration": 900, "alternatives": [{"text": "음 괜찮아"}]}))

    async def recv(self) -> str:
        item = await self.inbox.get()
        if item is None:
            raise ConnectionError
        return item

    async def close(self) -> None:
        await self.inbox.put(None)


async def test_audio_forwarded_and_finalize_emits_transcript() -> None:
    ws = FakeWs()

    async def fetcher(client_id: str, secret: str) -> tuple[str, float]:
        return "jwt", 1e12

    async def connector(url: str, headers: dict[str, str]) -> FakeWs:
        return ws

    auth = RtzrAuth("id", "secret", fetcher=fetcher)
    processor = RtzrSttProcessor(lambda: RtzrSession(auth, connector=connector))
    frames = [
        InputAudioRawFrame(audio=b"\x01\x00" * 160, sample_rate=16000, num_channels=1),
        VADUserStoppedSpeakingFrame(),
        SleepFrame(sleep=0.1),
    ]
    down, _ = await run_test(processor, frames_to_send=frames)
    finals = [f for f in down if isinstance(f, TranscriptionFrame)]
    interims = [f for f in down if isinstance(f, InterimTranscriptionFrame)]
    assert [f.text for f in finals] == ["음 괜찮아"]
    assert finals[0].finalized
    assert [f.text for f in interims] == ["음 괜"]
    assert ws.sent[0] == b"\x01\x00" * 160 and FINALIZE in ws.sent
