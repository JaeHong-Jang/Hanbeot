"""축소어·맥락 단서 플래그 M7 (파이프라인 설계 v1.2 §3).

사전은 `rules.yaml`의 `mismatch_*_words`. 띄어쓰기를 지운 뒤 부분 문자열로 찾는다.
- 축소어("괜찮아·그냥·몰라…")는 **응답 위치**(한벗이 바로 앞에서 물었음)일 때만 1.
- 신체 호소("피곤·잠을 못·머리 아파…")는 위치와 무관.
- 반복 주제: 지난 대화의 부정 주제 단어가 다시 나옴(주제 단어 목록은 호출 쪽이 준다).
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import NamedTuple

from app.domain.rules import MismatchRules, get_rules


class CueFlags(NamedTuple):
    """M7 출력."""

    minimizer: bool
    body_complaint: bool
    repeated_topic: bool


def normalize(text: str) -> str:
    """비교용: 공백을 모두 지운다."""
    return "".join(text.split())


def contains_any(text: str, words: Iterable[str]) -> bool:
    """정규화한 text에 정규화한 단어가 하나라도 있나."""
    compact = normalize(text)
    return any(normalize(word) in compact for word in words if normalize(word))


def has_minimizer(text: str, in_response_position: bool, rules: MismatchRules | None = None) -> bool:
    """응답 위치의 축소어."""
    active = rules or get_rules().mismatch
    return in_response_position and contains_any(text, active.minimizer_words)


def has_body_complaint(text: str, rules: MismatchRules | None = None) -> bool:
    """신체 호소어. 한국에서는 마음의 고통이 몸 증상으로 자주 나타난다(E §b)."""
    active = rules or get_rules().mismatch
    return contains_any(text, active.body_complaint_words)


def has_repeated_topic(text: str, previous_negative_topics: Iterable[str]) -> bool:
    """지난 대화의 부정 주제 단어가 이번 턴에 다시 나옴."""
    return contains_any(text, previous_negative_topics)


def is_short_denial(text: str, rules: MismatchRules | None = None) -> bool:
    """확인 뒤 "아니 괜찮아"류의 짧은 부정."""
    active = rules or get_rules().mismatch
    return contains_any(text, active.denial_phrases)


def cue_flags(
    text: str,
    in_response_position: bool,
    previous_negative_topics: Iterable[str],
    rules: MismatchRules | None = None,
) -> CueFlags:
    """M7 플래그 세 개."""
    active = rules or get_rules().mismatch
    return CueFlags(
        minimizer=has_minimizer(text, in_response_position, active),
        body_complaint=has_body_complaint(text, active),
        repeated_topic=has_repeated_topic(text, previous_negative_topics),
    )
