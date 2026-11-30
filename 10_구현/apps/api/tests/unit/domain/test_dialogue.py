"""말 만들기 규칙: 응답 머리 태그 떼기, 문장 자르기, 프롬프트 채우기."""

from app.domain.checkin import CheckinAction
from app.domain.crisis import CrisisLevel
from app.domain.dialogue import fill_system_prompt, parse_head, speech_level, split_sentences, turn_acts
from app.domain.modes import Mode
from app.domain.voice_style import StyleKey


def test_parse_head_takes_both_tags_in_any_order() -> None:
    head = parse_head("<risk>L0</risk>\n<<v:style=warm;i=0.8>>\n그래, 알겠어.")
    assert head is not None
    assert (head.risk, head.style.key if head.style else None, head.body) == (CrisisLevel.L0, StyleKey.WARM,
                                                                               "그래, 알겠어.")
    swapped = parse_head("<<v:style=calm;i=0.6>>\n<risk>L2</risk>\n음.")
    assert swapped is not None and swapped.risk is CrisisLevel.L2


def test_parse_head_waits_for_incomplete_tag_line() -> None:
    assert parse_head("<risk>L") is None
    assert parse_head("<risk>L0</risk>\n<<v:sty") is None
    final = parse_head("<risk>L1</risk>", final=True)
    assert final is not None and final.risk is CrisisLevel.L1 and final.body == ""


def test_parse_head_without_tags_is_all_body() -> None:
    head = parse_head("다행이다.\n")
    assert head is not None and head.risk is None and head.body == "다행이다.\n"


def test_split_sentences_keeps_tail() -> None:
    assert split_sentences("다행이다. 그래도 놀랐겠다! 그때") == (["다행이다.", "그래도 놀랐겠다!"], "그때")


def test_fill_system_prompt_replaces_known_blocks_only() -> None:
    template = "[모드] {mode}\n{speech_level}\n[목소리 언급] {voice_mention}\n{affect_text}\n{turn_acts}\n" \
               "{memory_block}\n`<<v:style={gentle_low|calm|warm|bright|neutral};i={0.5~1.0}>>`"
    filled = fill_system_prompt(template, Mode.LISTEN, "반말", False, "특별한 단서 없음.",
                                turn_acts(CheckinAction.CONFIRM, False), "")
    assert "[모드] 들어줘" in filled and "[목소리 언급] 금지" in filled and "(없음)" in filled
    assert "{gentle_low|calm|warm|bright|neutral}" in filled
    assert "<risk>L0</risk>" in filled and "목소리 언급 금지" in filled


def test_speech_level() -> None:
    assert speech_level("괜찮아요") == "존댓말"
    assert speech_level("괜찮아") == "반말"
