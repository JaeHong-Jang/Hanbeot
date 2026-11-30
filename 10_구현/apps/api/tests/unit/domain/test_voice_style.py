"""M13 스타일 결정(설계 §5.2): 위기 → neutral, 확인 → gentle_low, 확신 낮음 → warm, 확신 높음 → 태그."""

from app.domain.checkin import CheckinAction
from app.domain.voice_style import StyleKey, StyleTag, decide_style, parse_style_tag


def test_parse_style_tag() -> None:
    assert parse_style_tag("<<v:style=gentle_low;i=0.7>>") == StyleTag(StyleKey.GENTLE_LOW, 0.7)
    assert parse_style_tag("<<v:style=angry;i=0.7>>") is None
    assert parse_style_tag("그냥 문장") is None


def test_crisis_is_neutral_and_confirm_is_gentle_low() -> None:
    tag = StyleTag(StyleKey.BRIGHT, 0.9)
    assert decide_style(tag, 0.95, None, in_crisis=True).key is StyleKey.NEUTRAL
    gentle = decide_style(tag, 0.95, CheckinAction.CONFIRM, in_crisis=False)
    assert (gentle.key, gentle.tempo, gentle.breath) == (StyleKey.GENTLE_LOW, 0.9, True)


def test_low_confidence_ignores_claude_tag() -> None:
    assert decide_style(StyleTag(StyleKey.BRIGHT, 0.9), 0.4, None, in_crisis=False).key is StyleKey.WARM
    assert decide_style(StyleTag(StyleKey.BRIGHT, 0.9), None, None, in_crisis=False).key is StyleKey.WARM


def test_confident_tag_is_used_with_clamped_intensity() -> None:
    style = decide_style(StyleTag(StyleKey.BRIGHT, 1.4), 0.8, CheckinAction.ACCEPT, in_crisis=False)
    assert (style.key, style.intensity, style.tempo) == (StyleKey.BRIGHT, 1.0, 1.02)
