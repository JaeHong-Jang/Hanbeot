"""RTZR(리턴제로, VITO) 스트리밍 STT 어댑터 — WebSocket 방식.

공식 문서(2026-12-01 확인): https://developers.rtzr.ai/docs/en/stt-streaming/websocket , /authentications
- 인증: POST https://openapi.vito.ai/v1/authenticate (form: client_id, client_secret) → {access_token, expire_at}.
  토큰 수명 6시간 → expire_at 5분 전까지 재사용하고 그 뒤 다시 받는다.
- 스트리밍: wss://openapi.vito.ai/v1/transcribe:streaming?sample_rate=…&encoding=LINEAR16&…, 헤더 Authorization: Bearer.
  오디오는 바이너리 메시지(LINEAR16 원시 PCM). 턴 끝은 {"type":"Finalize"}(연결 유지), 세션 끝은 텍스트 "EOS".
- 응답: {seq, start_at(ms), duration(ms), final, alternatives:[{text, confidence, words?}]}.
- **use_disfluency_filter=false(기본)**: "음… 그…" 같은 간투사를 지우지 않는다. 머뭇거림은 M9 단서다.
- domain=CALL(가까운 마이크), model_name=sommers_ko. 오디오 없이 60초가 지나면 서버가 연결을 닫을 수 있다.
- 비밀값은 settings(.env)에서만 읽고 로그에 남기지 않는다. 사용자 발화 원문도 로그에 남기지 않는다(CLAUDE.md 6).
"""

from __future__ import annotations

import asyncio
import json
import time
import urllib.parse
import urllib.request
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Protocol

API_BASE = "https://openapi.vito.ai"
WS_BASE = "wss://openapi.vito.ai/v1/transcribe:streaming"
REFRESH_MARGIN_SEC = 300
FINALIZE = json.dumps({"type": "Finalize"})
EOS = "EOS"


@dataclass(frozen=True)
class RtzrConfig:
    """DecoderConfig(쿼리 파라미터). 값의 뜻은 공식 문서 'Common DecoderConfig'."""

    sample_rate: int = 16000
    encoding: str = "LINEAR16"
    model_name: str = "sommers_ko"
    domain: str = "CALL"
    use_itn: bool = True
    use_disfluency_filter: bool = False  # 머뭇거림 유지(M9 단서)
    use_profanity_filter: bool = False
    use_punctuation: bool = True
    keywords: str = ""  # "단어:점수,단어" (한글·공백만)


@dataclass(frozen=True)
class SttResult:
    """서버 응답 하나. final이 아니면 중간 결과."""

    text: str
    final: bool
    start_ms: int
    duration_ms: int


def streaming_url(config: RtzrConfig) -> str:
    params: dict[str, str] = {
        "sample_rate": str(config.sample_rate),
        "encoding": config.encoding,
        "model_name": config.model_name,
        "domain": config.domain,
        "use_itn": str(config.use_itn).lower(),
        "use_disfluency_filter": str(config.use_disfluency_filter).lower(),
        "use_profanity_filter": str(config.use_profanity_filter).lower(),
        "use_punctuation": str(config.use_punctuation).lower(),
    }
    if config.keywords:
        params["keywords"] = config.keywords
    return f"{WS_BASE}?{urllib.parse.urlencode(params)}"


def parse_message(raw: str | bytes) -> SttResult | None:
    """서버 메시지 → SttResult. 결과가 아닌 메시지(빈 대안 등)는 None."""
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return None
    if not isinstance(data, dict):
        return None
    alternatives = data.get("alternatives") or []
    if not alternatives:
        return None
    text = str(alternatives[0].get("text", "")).strip()
    return SttResult(text=text, final=bool(data.get("final")), start_ms=int(data.get("start_at", 0)),
                     duration_ms=int(data.get("duration", 0)))


TokenFetcher = Callable[[str, str], Awaitable[tuple[str, float]]]


async def fetch_token(client_id: str, client_secret: str) -> tuple[str, float]:
    """POST /v1/authenticate → (access_token, expire_at 유닉스초). 표준 라이브러리만(별도 HTTP 의존성 없음)."""
    body = urllib.parse.urlencode({"client_id": client_id, "client_secret": client_secret}).encode()
    request = urllib.request.Request(f"{API_BASE}/v1/authenticate", data=body, method="POST",
                                     headers={"accept": "application/json",
                                              "Content-Type": "application/x-www-form-urlencoded"})

    def call() -> dict[str, Any]:
        with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310 - 고정 https 주소
            return dict(json.loads(response.read()))

    data = await asyncio.to_thread(call)
    return str(data["access_token"]), float(data["expire_at"])


class RtzrAuth:
    """토큰 캐시. 만료 5분 전이면 새로 받는다."""

    def __init__(self, client_id: str, client_secret: str, fetcher: TokenFetcher = fetch_token,
                 clock: Callable[[], float] = time.time) -> None:
        if not client_id or not client_secret:
            raise ValueError("RTZR_CLIENT_ID / RTZR_CLIENT_SECRET 가 .env에 없다")
        self._client_id = client_id
        self._client_secret = client_secret
        self._fetcher = fetcher
        self._clock = clock
        self._token = ""
        self._expire_at = 0.0
        self._lock = asyncio.Lock()

    async def token(self) -> str:
        async with self._lock:
            if not self._token or self._clock() >= self._expire_at - REFRESH_MARGIN_SEC:
                self._token, self._expire_at = await self._fetcher(self._client_id, self._client_secret)
            return self._token


class WebSocketLike(Protocol):
    async def send(self, message: str | bytes) -> None: ...
    async def recv(self) -> str | bytes: ...
    async def close(self) -> None: ...


Connector = Callable[[str, dict[str, str]], Awaitable[WebSocketLike]]


async def connect_websocket(url: str, headers: dict[str, str]) -> WebSocketLike:
    import websockets

    connection: WebSocketLike = await websockets.connect(url, additional_headers=headers, max_size=None)
    return connection


class RtzrSession:
    """세션 하나 = 연결 하나. 턴마다 finalize()로 끝을 알리고 연결은 이어 쓴다."""

    def __init__(self, auth: RtzrAuth, config: RtzrConfig | None = None,
                 connector: Connector = connect_websocket) -> None:
        self._auth = auth
        self._config = config or RtzrConfig()
        self._connector = connector
        self._ws: WebSocketLike | None = None

    @property
    def connected(self) -> bool:
        return self._ws is not None

    async def open(self) -> None:
        token = await self._auth.token()
        self._ws = await self._connector(streaming_url(self._config), {"Authorization": f"Bearer {token}"})

    async def send_audio(self, pcm: bytes) -> None:
        if self._ws is not None and pcm:
            await self._ws.send(pcm)

    async def finalize(self) -> None:
        """사용자 턴 끝(VAD·Smart Turn): 서버 끝점 검출을 기다리지 않고 최종 결과를 받는다."""
        if self._ws is not None:
            await self._ws.send(FINALIZE)

    async def end(self) -> None:
        """세션 끝: EOS를 보내면 서버가 남은 결과를 보낸 뒤 연결을 닫는다(results()가 끝난다)."""
        if self._ws is not None:
            await self._ws.send(EOS)

    async def close(self) -> None:
        """강제로 닫는다(파이프라인 종료·취소)."""
        if self._ws is None:
            return
        ws, self._ws = self._ws, None
        await ws.close()

    async def results(self) -> AsyncIterator[SttResult]:
        """서버가 연결을 닫을 때까지 결과를 하나씩 낸다."""
        ws = self._ws
        if ws is None:
            return
        while True:
            try:
                raw = await ws.recv()
            except Exception:  # 연결 종료(websockets.ConnectionClosed 등)
                return
            result = parse_message(raw)
            if result is not None:
                yield result


class RtzrClient:
    """STTClient 구현: 오디오 스트림 하나 → 최종 전사 문장들(파이프라인 밖 일괄 테스트용)."""

    def __init__(self, auth: RtzrAuth, config: RtzrConfig | None = None,
                 connector: Connector = connect_websocket) -> None:
        self._auth = auth
        self._config = config
        self._connector = connector

    async def transcribe_stream(self, audio: AsyncIterator[bytes]) -> AsyncIterator[str]:
        session = RtzrSession(self._auth, self._config, self._connector)
        await session.open()

        async def pump() -> None:
            async for chunk in audio:
                await session.send_audio(chunk)
            await session.finalize()
            await session.end()

        task = asyncio.create_task(pump())
        try:
            async for result in session.results():
                if result.final and result.text:
                    yield result.text
        finally:
            await task
            await session.close()


def default_rtzr_auth() -> RtzrAuth:
    from app.config import get_settings

    settings = get_settings()
    return RtzrAuth(settings.rtzr_client_id, settings.rtzr_client_secret)
