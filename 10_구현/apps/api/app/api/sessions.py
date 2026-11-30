"""통화 세션 생성·종료, WebRTC 오퍼 교환 (P0-1). 세션 저장·동의 조회는 아직 없다(TODO)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.config import get_settings
from app.domain.consent import Consent
from app.domain.modes import Mode
from app.pipeline.build import SessionContext

router = APIRouter(prefix="/sessions", tags=["sessions"])


class CreateSessionRequest(BaseModel):
    mode: Mode = Mode.LISTEN


class SessionResponse(BaseModel):
    session_id: str
    mode: Mode


@router.post("", response_model=SessionResponse, status_code=201)
async def create_session(body: CreateSessionRequest) -> SessionResponse:
    """TODO: 세션 생성, 동의 확인 후 파이프라인 구성 (pipeline.build)."""
    raise HTTPException(status_code=501, detail="TODO: 세션 생성")


@router.delete("/{session_id}", status_code=204)
async def end_session(session_id: str) -> None:
    """TODO: 세션 종료, 요약 작업 큐 등록."""
    raise HTTPException(status_code=501, detail="TODO: 세션 종료")


class OfferRequest(BaseModel):
    """브라우저 WebRTC 오퍼. sensitive_consent는 개발용 — 실제로는 consents API의 저장값을 읽는다(TODO)."""

    sdp: str
    type: str
    mode: Mode = Mode.LISTEN
    sensitive_consent: bool = False


class OfferResponse(BaseModel):
    sdp: str
    type: str
    pc_id: str


@router.post("/offer", response_model=OfferResponse)
async def offer(body: OfferRequest) -> OfferResponse:
    """오퍼 → 통화 시작 → SDP 응답. VOICE_ENABLED=true일 때만(voice extra 필요)."""
    if not get_settings().voice_enabled:
        raise HTTPException(status_code=503, detail="음성 통화가 꺼져 있다(VOICE_ENABLED=false)")
    from app.voice.webrtc import start_call

    session = SessionContext(user_id="dev", mode=body.mode,
                             consent=Consent(basic=True, voice=False, sensitive=body.sensitive_consent))
    return OfferResponse(**await start_call(body.sdp, body.type, session))
