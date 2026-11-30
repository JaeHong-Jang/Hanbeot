"""개발용: 녹음 파일(WAV 16kHz mono) 하나로 실제 통화 한 번을 흉내 낸다 — 마이크가 없는 WSL에서 첫 실제 키 시험용.

python -m app.voice.run_file 입력.wav 출력.wav [--sensitive]
- 입력을 20ms씩 실시간 속도로 흘리고 끝에 무음 3초를 붙인다(VAD·Smart Turn이 턴 끝을 잡도록).
- 한벗 응답 TTS를 출력 WAV(24kHz)로 저장한다. 지연(stt_final_latency, ttfa)은 로그에 나온다(발화 원문 없음).
- --sensitive: 민감정보(S) 동의를 켠 것으로 보고 SER·운율·M9까지 돈다.
"""

from __future__ import annotations

import argparse
import asyncio
import wave
from pathlib import Path

from pipecat.frames.frames import EndFrame, Frame, InputAudioRawFrame, TTSAudioRawFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.workers.runner import WorkerRunner

from app.domain.consent import Consent
from app.domain.modes import Mode
from app.pipeline.build import SessionContext
from app.voice.assemble import INPUT_RATE, OUTPUT_RATE, core_processors

CHUNK_MS = 20


class AudioSink(FrameProcessor):
    """TTS 오디오를 모은다."""

    def __init__(self) -> None:
        super().__init__()
        self.pcm = bytearray()
        self.rate = OUTPUT_RATE

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, TTSAudioRawFrame):
            self.pcm += frame.audio
            self.rate = frame.sample_rate
        await self.push_frame(frame, direction)


def read_wav(path: Path) -> bytes:
    with wave.open(str(path), "rb") as reader:
        if reader.getframerate() != INPUT_RATE or reader.getnchannels() != 1 or reader.getsampwidth() != 2:
            raise SystemExit(f"{path}: 16kHz mono 16비트 WAV만 받는다 (ffmpeg -ar 16000 -ac 1 로 바꾸기)")
        return reader.readframes(reader.getnframes())


async def feed(worker: PipelineWorker, pcm: bytes) -> None:
    step = INPUT_RATE * 2 * CHUNK_MS // 1000
    padded = pcm + b"\x00\x00" * INPUT_RATE * 3
    for start in range(0, len(padded), step):
        await worker.queue_frame(InputAudioRawFrame(audio=padded[start:start + step], sample_rate=INPUT_RATE,
                                                    num_channels=1))
        await asyncio.sleep(CHUNK_MS / 1000)
    await asyncio.sleep(15)  # 응답 생성·합성 기다림
    await worker.queue_frame(EndFrame())


async def main_async(source: Path, target: Path, sensitive: bool) -> None:
    session = SessionContext(user_id="dev", mode=Mode.LISTEN,
                             consent=Consent(basic=True, voice=False, sensitive=sensitive))
    sink = AudioSink()
    worker = PipelineWorker(Pipeline([*core_processors(session), sink]),
                            params=PipelineParams(audio_in_sample_rate=INPUT_RATE, audio_out_sample_rate=OUTPUT_RATE),
                            enable_rtvi=False)
    feeder = asyncio.create_task(feed(worker, read_wav(source)))
    await WorkerRunner(handle_sigint=False).run(worker)
    await feeder
    with wave.open(str(target), "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(sink.rate)
        writer.writeframes(bytes(sink.pcm))
    print(f"응답 음성 {len(sink.pcm) / 2 / sink.rate:.1f}초 → {target}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--sensitive", action="store_true")
    args = parser.parse_args()
    asyncio.run(main_async(args.source, args.target, args.sensitive))


if __name__ == "__main__":
    main()

