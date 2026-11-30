"""실제 키 점검: Anthropic·Typecast·RTZR가 .env의 값으로 응답하는지 서비스별 OK/FAIL만 보여 준다.

실행(10_구현/apps/api에서, .env가 있는 곳):
    uv run python ../../scripts/check_keys.py
- 비밀값은 출력하지 않는다(앞 4글자와 길이만). 사용자 발화는 쓰지 않는다(고정 문장만).
- Anthropic: 설정 모델로 아주 짧은 요청 1회. Typecast: 설정 목소리로 한 단어 합성. RTZR: 토큰 발급만.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps" / "api"))

from app.config import get_settings  # noqa: E402


def masked(value: str) -> str:
    return f"{value[:4]}…({len(value)}자)" if value else "(비어 있음)"


async def check_anthropic() -> str:
    settings = get_settings()
    if not settings.anthropic_api_key:
        return "FAIL: ANTHROPIC_API_KEY 없음"
    from anthropic import AsyncAnthropic

    client = AsyncAnthropic(api_key=settings.anthropic_api_key)
    response = await client.messages.create(model=settings.claude_model, max_tokens=16,
                                            messages=[{"role": "user", "content": "ping이라고만 답해."}])
    return f"OK: {settings.claude_model} 응답 {response.usage.output_tokens}토큰"


async def check_typecast() -> str:
    settings = get_settings()
    if not settings.typecast_api_key or not settings.typecast_voice_id:
        return "FAIL: TYPECAST_API_KEY 또는 TYPECAST_VOICE_ID 없음"
    from app.services.typecast import default_typecast, wav_pcm

    audio = await default_typecast().synthesize("안녕")
    pcm, rate = wav_pcm(audio)
    return f"OK: '안녕' 합성 {len(pcm) / 2 / rate:.2f}초({rate}Hz)"


async def check_rtzr() -> str:
    settings = get_settings()
    if not settings.rtzr_client_id or not settings.rtzr_client_secret:
        return "FAIL: RTZR_CLIENT_ID 또는 RTZR_CLIENT_SECRET 없음"
    import time

    from app.services.rtzr import fetch_token

    token, expire_at = await fetch_token(settings.rtzr_client_id, settings.rtzr_client_secret)
    return f"OK: 토큰 발급({len(token)}자, {(expire_at - time.time()) / 3600:.1f}시간 유효)"


async def run_all() -> int:
    settings = get_settings()
    print(f"키: ANTHROPIC {masked(settings.anthropic_api_key)}, RTZR_ID {masked(settings.rtzr_client_id)}, "
          f"TYPECAST {masked(settings.typecast_api_key)}, VOICE_ID {masked(settings.typecast_voice_id)}")
    failures = 0
    for name, check in (("Anthropic", check_anthropic), ("Typecast", check_typecast), ("RTZR", check_rtzr)):
        try:
            result = await check()
        except Exception as error:  # 서비스별로 계속 진행
            result = f"FAIL: {type(error).__name__}: {str(error)[:160]}"
        failures += result.startswith("FAIL")
        print(f"{name:10s} {result}")
    return failures


def main() -> None:
    sys.exit(1 if asyncio.run(run_all()) else 0)


if __name__ == "__main__":
    main()
