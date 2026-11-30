"""한 턴의 말 만들기 규칙: 프롬프트 채우기, Claude 응답 머리(위험·목소리 태그) 떼기, 문장 자르기 (설계 §2·§4.5).

순수 함수만. 템플릿 파일 읽기는 pipeline이 한다.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.domain.checkin import CheckinAction
from app.domain.crisis import CrisisLevel
from app.domain.modes import RISK_TAG_INSTRUCTION, Mode
from app.domain.voice_style import TAG as STYLE_TAG
from app.domain.voice_style import StyleTag, parse_style_tag

RISK_TAG = re.compile(r"<risk>(L[012])</risk>")
SENTENCE_END = re.compile(r"(?<=[.?!…~])\s+|\n+")
JONDAE_END = re.compile(r"(요|니다|니까|세요|죠)[.?!~…]*$")

# 위기 고정 스크립트(설계서 5⑨). 임시 문구 — 전문가 자문 후 확정(PM·안전). 109 = 자살예방상담전화.
SAFETY_SCRIPT = (
    "지금 많이 힘들구나. 혼자 견디지 않았으면 좋겠어. "
    "지금 바로 109에 전화하면 전문 상담사와 이야기할 수 있어. 화면 아래 카드도 눌러 줘."
)

MODE_LABEL = {Mode.LISTEN: "들어줘", Mode.ORGANIZE: "정리해줘", Mode.ADVISE: "같이 고민해줘"}

AFFECT_TEXT = {
    CheckinAction.CONFIRM: "말은 괜찮다는 쪽인데 앞선 일과 목소리를 보면 어긋나 보임(확실하지 않음).",
    CheckinAction.LEAVE_DOOR: "말 그대로일 수도 있고 아닐 수도 있음(확실하지 않음).",
    CheckinAction.ACKNOWLEDGE_STRENGTH: "말은 힘든 일인데 목소리는 밝게 들림.",
}

TURN_ACTS = {
    CheckinAction.CONFIRM: (
        "받아 주기 1 + 앞선 일에 기댄 열린 초대 1 + 빠져나갈 길. 단정·반박 금지(\"괜찮다고 했는데\" 금지), "
        "부정하면 바로 받아들이기."
    ),
    CheckinAction.LEAVE_DOOR: "받아 주기 + 라벨 없이 여지 한 문장(\"나중에라도 생각나면 말해 줘\"). 질문 없음.",
    CheckinAction.ACCEPT: "말 그대로 받아들이기. 캐묻지 않기.",
    CheckinAction.ACKNOWLEDGE_STRENGTH: "버티는 힘 인정 + 속상함 반영. 캐묻지 않기.",
}
DEFAULT_ACTS = "모드 규칙대로 반영 위주. 질문은 하나까지."


@dataclass(frozen=True)
class ReplyHead:
    """Claude 응답 머리: 위험 태그, 목소리 태그, 태그 뒤 본문."""

    risk: CrisisLevel | None
    style: StyleTag | None
    body: str


def speech_level(text: str) -> str:
    """M4 간이판: 마지막 어절 종결어미로 반말/존댓말."""
    words = text.split()
    return "존댓말" if words and JONDAE_END.search(words[-1]) else "반말"


def affect_text(action: CheckinAction | None) -> str:
    """§4.5 `[지금 상태]` 서술. 라벨·확률은 넣지 않는다."""
    return AFFECT_TEXT.get(action, "특별한 단서 없음.") if action is not None else "특별한 단서 없음."


def turn_acts(action: CheckinAction | None, voice_mention_allowed: bool) -> str:
    """§4.4 행동 → `[이번 턴 행위]`. 목소리 언급은 옵트인일 때만(D11)."""
    acts = TURN_ACTS.get(action, DEFAULT_ACTS) if action is not None else DEFAULT_ACTS
    return acts + ("" if voice_mention_allowed else " 목소리 언급 금지.")


def fill_system_prompt(template: str, mode: Mode, level: str, voice_mention_allowed: bool, affect: str,
                       acts: str, memory_block: str) -> str:
    """system_v1 템플릿의 런타임 블록을 채우고 위험 태그 지시를 붙인다(알려진 자리만 바꾼다)."""
    filled = (
        template.replace("{mode}", MODE_LABEL[mode])
        .replace("{speech_level}", level)
        .replace("{voice_mention}", "허용" if voice_mention_allowed else "금지")
        .replace("{affect_text}", affect)
        .replace("{turn_acts}", acts)
        .replace("{memory_block}", memory_block or "(없음)")
    )
    return f"{filled}\n\n{RISK_TAG_INSTRUCTION} 위험 태그 줄 다음 줄에 목소리 태그를 쓴다."


def parse_head(buffer: str, final: bool = False) -> ReplyHead | None:
    """스트림 앞부분에서 태그 줄을 뗀다. 아직 태그가 더 올 수 있으면 None(final이면 끝까지 본다).

    태그 줄 = 위험 태그 또는 목소리 태그만 있는 줄. 순서는 상관없다.
    """
    risk: CrisisLevel | None = None
    style: StyleTag | None = None
    rest = buffer
    while True:
        stripped = rest.lstrip()
        if not stripped:
            return ReplyHead(risk, style, "") if final else None
        if "\n" not in stripped and not final and stripped.startswith("<"):
            return None  # 태그 줄이 아직 덜 왔다
        line, _, remainder = stripped.partition("\n")
        risk_match, style_match = RISK_TAG.search(line), STYLE_TAG.search(line)
        if risk_match is None and style_match is None:
            return ReplyHead(risk, style, stripped)
        if risk_match is not None:
            risk = CrisisLevel(risk_match.group(1))
        if style_match is not None:
            style = parse_style_tag(line)
        rest = remainder


def split_sentences(buffer: str) -> tuple[list[str], str]:
    """완성된 문장들과 남은 조각. 문장 끝 = 마침표·물음표·느낌표·말줄임·물결 뒤 공백, 또는 줄바꿈."""
    parts = SENTENCE_END.split(buffer)
    complete = [part.strip() for part in parts[:-1] if part.strip()]
    return complete, parts[-1]
