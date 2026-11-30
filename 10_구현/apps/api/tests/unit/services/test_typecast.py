"""Typecast 요청 모양(D §7.3~7.4): preset 스타일은 맥락 없이, warm은 smart + 맥락."""

import io
import wave

from app.domain.voice_style import StyleKey, VoiceStyle
from app.services.typecast import typecast_request, wav_pcm


def test_gentle_low_uses_tonedown_preset_without_context() -> None:
    style = VoiceStyle(StyleKey.GENTLE_LOW, 0.7, 0.9, True)
    body = typecast_request("tc_v", "ssfm-v31", "그래, 알겠어.", style, "앞 말", "")
    assert body["prompt"] == {"emotion_type": "preset", "emotion_preset": "tonedown", "emotion_intensity": 0.7}
    assert body["output"]["audio_tempo"] == 0.9 and body["output"]["target_lufs"] == -18
    assert "previous_text" not in body["prompt"]


def test_warm_uses_smart_with_trimmed_context() -> None:
    body = typecast_request("tc_v", "ssfm-v31", "다행이다.", VoiceStyle(StyleKey.WARM, 0.8, 1.0, False),
                            "가" * 1000, "다음")
    assert body["prompt"]["emotion_type"] == "smart"
    assert len(body["prompt"]["previous_text"]) == 400 and body["prompt"]["next_text"] == "다음"


def test_wav_pcm_roundtrip() -> None:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(24000)
        writer.writeframes(b"\x01\x00\x02\x00")
    assert wav_pcm(buffer.getvalue()) == (b"\x01\x00\x02\x00", 24000)
