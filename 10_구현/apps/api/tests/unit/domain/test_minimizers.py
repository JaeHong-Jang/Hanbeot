"""M7 플래그 (설계 §3): 축소어는 응답 위치에서만, 신체 호소, 반복 주제, 짧은 부정."""

import pytest

from app.domain.minimizers import (
    CueFlags,
    cue_flags,
    has_body_complaint,
    has_minimizer,
    has_repeated_topic,
    is_short_denial,
)


@pytest.mark.parametrize("text", ["괜찮아", "괜찮았어요", "그냥 그래", "몰라", "뭐 그렇지", "ㅎㅎ 별로"])
def test_minimizer_in_response_position(text: str) -> None:
    assert has_minimizer(text, in_response_position=True)


def test_minimizer_ignored_outside_response_position() -> None:
    assert not has_minimizer("괜찮아", in_response_position=False)


def test_no_minimizer_in_plain_sentence() -> None:
    assert not has_minimizer("오늘 발표 끝났어", in_response_position=True)


@pytest.mark.parametrize(("text", "expected"), [("요즘 너무 피곤해", True), ("잠을 못 잤어", True),
                                                ("머리 아파", True), ("잠깐만", False), ("밥 먹었어", False)])
def test_body_complaint(text: str, expected: bool) -> None:
    assert has_body_complaint(text) is expected


def test_repeated_topic() -> None:
    assert has_repeated_topic("또 발표 얘기야", ["발표", "교수님"])
    assert not has_repeated_topic("밥 먹었어", ["발표"])
    assert not has_repeated_topic("아무 말", [])


@pytest.mark.parametrize(("text", "expected"), [("아니 괜찮아", True), ("괜찮다니까", True), ("사실 좀 힘들어", False)])
def test_short_denial(text: str, expected: bool) -> None:
    assert is_short_denial(text) is expected


def test_cue_flags() -> None:
    assert cue_flags("괜찮아, 좀 피곤할 뿐", True, ["발표"]) == CueFlags(True, True, False)
