"""RTZR 어댑터: URL·응답 파싱·토큰 캐시·가짜 웹소켓으로 한 흐름."""

import asyncio
import json
from collections.abc import AsyncIterator
from urllib.parse import parse_qs, urlparse

import pytest

from app.services.rtzr import (
    EOS,
    FINALIZE,
    RtzrAuth,
    RtzrClient,
    RtzrConfig,
    RtzrSession,
    parse_message,
    streaming_url,
)


def test_streaming_url_keeps_disfluencies() -> None:
    query = parse_qs(urlparse(streaming_url(RtzrConfig())).query)
    assert query["use_disfluency_filter"] == ["false"]
    assert query["sample_rate"] == ["16000"]
    assert query["encoding"] == ["LINEAR16"]
    assert urlparse(streaming_url(RtzrConfig())).path == "/v1/transcribe:streaming"


def test_parse_message() -> None:
    msg = json.dumps({"seq": 0, "start_at": 120, "duration": 900, "final": True,
                      "alternatives": [{"text": " 음 괜찮아 ", "confidence": 0.8}]})
    result = parse_message(msg)
    assert result is not None
    assert (result.text, result.final, result.start_ms, result.duration_ms) == ("음 괜찮아", True, 120, 900)
    assert parse_message('{"alternatives": []}') is None
    assert parse_message("not json") is None


async def test_token_is_cached_until_near_expiry() -> None:
    calls: list[float] = []
    now = [1000.0]

    async def fetcher(client_id: str, secret: str) -> tuple[str, float]:
        calls.append(now[0])
        return f"tok{len(calls)}", now[0] + 6 * 3600

    auth = RtzrAuth("id", "secret", fetcher=fetcher, clock=lambda: now[0])
    assert await auth.token() == "tok1"
    now[0] += 3600
    assert await auth.token() == "tok1"
    now[0] += 5 * 3600 - 200  # 만료 5분 안
    assert await auth.token() == "tok2"
    assert len(calls) == 2


def test_auth_requires_keys() -> None:
    with pytest.raises(ValueError):
        RtzrAuth("", "")


class FakeWs:
    """보낸 메시지를 모으고, Finalize·EOS에 맞춰 서버 응답을 흉내 낸다."""

    def __init__(self) -> None:
        self.sent: list[str | bytes] = []
        self.inbox: asyncio.Queue[str | None] = asyncio.Queue()
        self.closed = False

    async def send(self, message: str | bytes) -> None:
        self.sent.append(message)
        if message == FINALIZE:
            await self.inbox.put(json.dumps({"start_at": 0, "duration": 0, "final": False,
                                             "alternatives": [{"text": "괜찮"}]}))
            await self.inbox.put(json.dumps({"start_at": 0, "duration": 800, "final": True,
                                             "alternatives": [{"text": "괜찮아"}]}))
        if message == EOS:
            await self.inbox.put(None)

    async def recv(self) -> str:
        item = await self.inbox.get()
        if item is None:
            raise ConnectionError("closed by server")
        return item

    async def close(self) -> None:
        self.closed = True


async def fake_fetcher(client_id: str, secret: str) -> tuple[str, float]:
    return "jwt", 1e12


async def test_client_flow_with_fake_websocket() -> None:
    ws = FakeWs()
    seen: dict[str, object] = {}

    async def connector(url: str, headers: dict[str, str]) -> FakeWs:
        seen["url"], seen["headers"] = url, headers
        return ws

    async def audio() -> AsyncIterator[bytes]:
        for _ in range(3):
            yield b"\x00\x00" * 160

    client = RtzrClient(RtzrAuth("id", "secret", fetcher=fake_fetcher), connector=connector)
    texts = [text async for text in client.transcribe_stream(audio())]
    assert texts == ["괜찮아"]
    assert seen["headers"] == {"Authorization": "Bearer jwt"}
    assert ws.sent[:3] == [b"\x00\x00" * 160] * 3
    assert ws.sent[3:] == [FINALIZE, EOS]
    assert ws.closed


async def test_session_open_send_finalize() -> None:
    ws = FakeWs()

    async def connector(url: str, headers: dict[str, str]) -> FakeWs:
        return ws

    session = RtzrSession(RtzrAuth("id", "secret", fetcher=fake_fetcher), connector=connector)
    await session.open()
    await session.send_audio(b"\x01\x00")
    await session.send_audio(b"")  # 빈 조각은 보내지 않는다
    await session.finalize()
    finals = []
    async for result in session.results():
        if result.final:
            finals.append(result.text)
            await session.end()
    assert finals == ["괜찮아"]
    assert ws.sent == [b"\x01\x00", FINALIZE, EOS]
