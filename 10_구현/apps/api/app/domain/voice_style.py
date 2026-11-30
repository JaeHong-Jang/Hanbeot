"""M13 스타일 결정: Claude 목소리 태그 + SER 확신 + 이번 턴 행동 → `VoiceStyle` (설계 §5.2).

- Claude가 태그(`<<v:style=gentle_low;i=0.7>>`)를 제안하고, 여기서 최종 결정한다.
- 확신이 낮으면 Claude 태그를 무시하고 `warm`. 위기는 `neutral` 고정. 확인 질문(CONFIRM)은 `gentle_low`.
- 스타일 값(강도·속도)은 rules.yaml `voice_styles`(설계값). 엔진별 변환은 services(typecast.py)에서 한다.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import NamedTuple

from app.domain.checkin import CheckinAction
from app.domain.rules import Rules, get_rules

TAG = re.compile(r"<<v:style=([a-z_]+);i=([0-9.]+)>>")


class StyleKey(StrEnum):
    """§5.2 스타일 키."""

    GENTLE_LOW = "gentle_low"
    WARM = "warm"
    CALM = "calm"
    BRIGHT = "bright"
    NEUTRAL = "neutral"


class StyleTag(NamedTuple):
    """Claude가 제안한 스타일."""

    key: StyleKey
    intensity: float


@dataclass(frozen=True)
class VoiceStyle:
    """TTS 요청에 넘길 최종 스타일. breath = 턴 첫머리 숨 1회(엔진 지원 시)."""

    key: StyleKey
    intensity: float
    tempo: float
    breath: bool


def parse_style_tag(text: str) -> StyleTag | None:
    """문자열에서 첫 스타일 태그. 없거나 모르는 키면 None."""
    match = TAG.search(text)
    if match is None:
        return None
    name, intensity = match.groups()
    if name not in {key.value for key in StyleKey}:
        return None
    return StyleTag(StyleKey(name), float(intensity))


def table_style(key: StyleKey, rules: Rules) -> VoiceStyle:
    """rules.yaml 표의 기본 강도·속도."""
    row = rules.voice_styles[key.value]
    return VoiceStyle(key=key, intensity=row["intensity"], tempo=row["tempo"], breath=key is StyleKey.GENTLE_LOW)


def decide_style(tag: StyleTag | None, ser_confidence: float | None, action: CheckinAction | None,
                 in_crisis: bool, rules: Rules | None = None) -> VoiceStyle:
    """§5.2 표. ser_confidence = 이번 턴 SER 최대 확률(없으면 None = 낮음으로 본다)."""
    active = rules or get_rules()
    if in_crisis:
        return table_style(StyleKey.NEUTRAL, active)
    if action is CheckinAction.CONFIRM:
        return table_style(StyleKey.GENTLE_LOW, active)
    confident = ser_confidence is not None and ser_confidence >= active.voice_style_confidence_min
    if tag is None or not confident or tag.key is StyleKey.NEUTRAL:
        return table_style(StyleKey.WARM, active)
    base = table_style(tag.key, active)
    return VoiceStyle(key=base.key, intensity=min(max(tag.intensity, 0.5), 1.0), tempo=base.tempo, breath=base.breath)
