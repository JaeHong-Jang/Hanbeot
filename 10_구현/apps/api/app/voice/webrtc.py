"""브라우저 통화: WebRTC 오퍼 → 응답(SmallWebRTC, aiortc) + 파이프라인 실행.

아키텍처 README: 브라우저 마이크 ─WebRTC─▶ api transport.input.

- STUN만 쓴다(같은 망·개발용). 배포에서는 TURN 서버를 설정한다(TODO).
- 통화 하나 = 작업 하나. 연결이 끊기면 파이프라인이 끝난다(transport가 EndFrame을 보냄).
"""

from __future__ import annotations

import asyncio

from pipecat.transports.base_transport import TransportParams
from pipecat.transports.smallwebrtc.connection import SmallWebRTCConnection
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport
from pipecat.workers.runner import WorkerRunner

from app.pipeline.build import SessionContext
from app.voice.assemble import INPUT_RATE, OUTPUT_RATE, build_worker

ICE_SERVERS = ["stun:stun.l.google.com:19302"]
_CALLS: set[asyncio.Task[None]] = set()


async def start_call(sdp: str, sdp_type: str, session: SessionContext) -> dict[str, str]:
    """오퍼를 받아 통화를 시작하고 SDP 응답을 돌려준다."""
    connection = SmallWebRTCConnection(ice_servers=ICE_SERVERS)
    await connection.initialize(sdp=sdp, type=sdp_type)
    transport = SmallWebRTCTransport(
        webrtc_connection=connection,
        params=TransportParams(audio_in_enabled=True, audio_out_enabled=True, audio_in_sample_rate=INPUT_RATE,
                               audio_out_sample_rate=OUTPUT_RATE),
    )
    worker = build_worker(transport, session)
    call = asyncio.create_task(WorkerRunner(handle_sigint=False).run(worker))
    _CALLS.add(call)
    call.add_done_callback(_CALLS.discard)
    answer = connection.get_answer()  # type: ignore[no-untyped-call]  # pipecat 함수에 타입 표시가 없다
    if answer is None:
        raise RuntimeError("SDP 응답을 만들지 못했다")
    return {"sdp": str(answer["sdp"]), "type": str(answer["type"]), "pc_id": str(answer["pc_id"])}
