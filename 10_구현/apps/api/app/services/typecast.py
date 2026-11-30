"""Typecast TTS 어댑터 (TTSClient, M14). 대안: ElevenLabs.

요청 모양은 `05_리서치/논문 딥리서치 2026-11/D_사람같은TTS.md` §7.3~7.4·예시 ④를 따른다(ssfm-v31).
- 모드 선택 규칙: 확신 높은 부정(`gentle_low`·`calm`) 등 preset 스타일은 `emotion_type: preset`(맥락 없음, 미러링 회피).
  `warm`(기본)은 `emotion_type: smart` + `previous_text`(최근 200~400자) + `next_text`.
- 속도·높이는 `output.audio_tempo`·`audio_pitch`, 음량은 `target_lufs` −18(휴대폰 스피커 가정값).
- TODO(키 받은 뒤): 엔드포인트·헤더 이름을 설치 시점 Typecast 문서로 확인한다. 필드 변환은 `typecast_request` 한 곳.
- 사용자 발화 원문이 `previous_text`로 업체에 간다 → 처리방침 확인 필요(설계 §7.4). 로그에는 남기지 않는다.
"""

from __future__ import annotations

import io
import wave
from typing import Any

from app.domain.voice_style import StyleKey, VoiceStyle

PRESETS = {
    StyleKey.GENTLE_LOW: "tonedown",
    StyleKey.CALM: "normal",
    StyleKey.BRIGHT: "happy",
    StyleKey.NEUTRAL: "normal",
}
CONTEXT_CHARS = 400
TARGET_LUFS = -18


def typecast_request(voice_id: str, model: str, sentence: str, style: VoiceStyle | None, previous_text: str,
                     next_text: str) -> dict[str, Any]:
    """M13 스타일 → Typecast 요청 본문."""
    key = style.key if style is not None else StyleKey.WARM
    prompt: dict[str, Any]
    if key in PRESETS:
        intensity = style.intensity if style is not None else 0.8
        prompt = {"emotion_type": "preset", "emotion_preset": PRESETS[key], "emotion_intensity": intensity}
    else:
        prompt = {"emotion_type": "smart", "previous_text": previous_text[-CONTEXT_CHARS:], "next_text": next_text}
    return {
        "voice_id": voice_id,
        "model": model,
        "language": "kor",
        "text": sentence,
        "prompt": prompt,
        "output": {"audio_format": "wav", "audio_tempo": style.tempo if style is not None else 1.0,
                   "audio_pitch": 0, "target_lufs": TARGET_LUFS},
    }


def wav_pcm(data: bytes) -> tuple[bytes, int]:
    """WAV → (16비트 PCM, 샘플레이트). Pipecat 출력 프레임용. mono가 아니면 ValueError."""
    with wave.open(io.BytesIO(data), "rb") as reader:
        if reader.getnchannels() != 1 or reader.getsampwidth() != 2:
            raise ValueError("16비트 mono WAV만 받는다")
        return reader.readframes(reader.getnframes()), reader.getframerate()


class TypecastClient:
    """TTSClient 구현. httpx 비동기 요청."""

    def __init__(self, api_key: str, voice_id: str, model: str, base_url: str) -> None:
        self.api_key = api_key
        self.voice_id = voice_id
        self.model = model
        self.base_url = base_url.rstrip("/")

    async def synthesize(self, sentence: str, style: VoiceStyle | None = None, previous_text: str = "",
                         next_text: str = "") -> bytes:
        import httpx

        body = typecast_request(self.voice_id, self.model, sentence, style, previous_text, next_text)
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(f"{self.base_url}/v1/text-to-speech", json=body,
                                         headers={"X-API-KEY": self.api_key})
            response.raise_for_status()
            return response.content


def default_typecast() -> TypecastClient:
    from app.config import get_settings

    settings = get_settings()
    return TypecastClient(settings.typecast_api_key, settings.typecast_voice_id, settings.typecast_model,
                          settings.typecast_base_url)
