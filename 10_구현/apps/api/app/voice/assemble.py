"""한 통화의 Pipecat 파이프라인 조립 (설계 §2 한 턴의 흐름).

transport.input → Silero VAD → RTZR STT(VAD 끝에 Finalize) → 사용자 턴(Smart Turn v3, Pipecat 기본 전략)
  → HanbeotTurnProcessor(위기·SER·운율·M9·Claude·스타일·TTS) → transport.output
- 입력 16kHz mono(SER·운율·RTZR이 모두 16kHz), 출력 24kHz(Typecast WAV를 그대로).
- 키(.env): ANTHROPIC_API_KEY, RTZR_CLIENT_ID/SECRET, TYPECAST_API_KEY, TYPECAST_VOICE_ID.
"""

from __future__ import annotations

from typing import Any

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker
from pipecat.processors.audio.vad_processor import VADProcessor
from pipecat.processors.frame_processor import FrameProcessor
from pipecat.turns.user_turn_processor import UserTurnProcessor

from app.pipeline.build import SessionContext, make_turn_processor
from app.pipeline.processors.stt_rtzr import RtzrSttProcessor
from app.services.rtzr import RtzrSession, default_rtzr_auth

INPUT_RATE = 16000
OUTPUT_RATE = 24000


def core_processors(session: SessionContext) -> list[FrameProcessor]:
    """전송부를 뺀 가운데 부분(VAD → STT → 턴 → 한벗)."""
    auth = default_rtzr_auth()
    turn_processor: FrameProcessor = make_turn_processor(session)
    return [
        VADProcessor(vad_analyzer=SileroVADAnalyzer()),
        RtzrSttProcessor(lambda: RtzrSession(auth)),
        UserTurnProcessor(),  # 기본 전략: VAD로 시작, Smart Turn v3(로컬)로 끝
        turn_processor,
    ]


def build_worker(transport: Any, session: SessionContext) -> PipelineWorker:
    """전송부(transport.input/output)를 앞뒤에 붙여 실행 단위를 만든다."""
    pipeline = Pipeline([transport.input(), *core_processors(session), transport.output()])
    return PipelineWorker(pipeline, params=PipelineParams(audio_in_sample_rate=INPUT_RATE,
                                                          audio_out_sample_rate=OUTPUT_RATE),
                          enable_rtvi=False)
