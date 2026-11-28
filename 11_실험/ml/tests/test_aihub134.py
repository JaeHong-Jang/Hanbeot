"""AI Hub 134 정리 규칙 테스트: 시각 파싱, 짝 단위 분할, 구간 병합."""

from aihub134.index import parse_seconds
from aihub134.segment import MergeRule, merge_conversation
from aihub134.split import assign_components, components


def utt(speaker: str, start: float, end: float, target: str = "기쁨", order: int = 0) -> dict:
    return {
        "utt_id": f"u{order}", "conv_id": "c", "speaker_id": speaker, "partner_id": "B" if speaker == "A" else "A",
        "channel": 0 if speaker == "A" else 1, "start": start, "end": end, "order": order, "text": "t",
        "target": target, "polarity": "pos", "label4": "joy", "level": "보통", "verify_agrees": True,
    }


def test_parse_seconds_handles_thousands_comma() -> None:
    assert parse_seconds("1,001.22") == 1001.22
    assert parse_seconds("3.53") == 3.53


def test_components_groups_connected_speakers() -> None:
    groups = components([("A", "B"), ("B", "C"), ("D", "E")])
    assert sorted(sorted(members) for members in groups.values()) == [["A", "B", "C"], ["D", "E"]]


def test_assign_components_keeps_component_together() -> None:
    groups = components([("A", "B"), ("C", "D"), ("E", "F"), ("G", "H")])
    assignment = assign_components(groups, {"test": 0.25, "train": 0.75}, seed=0)
    for members in groups.values():
        assert len({assignment[m] for m in members}) == 1
    assert sorted(assignment.values()).count("test") == 2


def test_merge_same_speaker_short_gap() -> None:
    segments = merge_conversation([utt("A", 0.0, 1.0, order=0), utt("A", 1.5, 3.0, order=1)], MergeRule())
    assert len(segments) == 1
    assert segments[0].duration == 3.0


def test_partner_backchannel_does_not_break_turn() -> None:
    rows = [utt("A", 0.0, 1.0, order=0), utt("B", 1.1, 1.4, order=1), utt("A", 1.5, 3.0, order=2)]
    segments = merge_conversation(rows, MergeRule())
    assert [seg.speaker_id for seg in segments] == ["A", "B"]


def test_partner_long_turn_breaks() -> None:
    rows = [utt("A", 0.0, 1.0, order=0), utt("B", 1.1, 2.4, order=1), utt("A", 2.5, 3.0, order=2)]
    assert [seg.speaker_id for seg in merge_conversation(rows, MergeRule())] == ["A", "B", "A"]


def test_merge_breaks_on_label_change_gap_and_max_len() -> None:
    rule = MergeRule(max_gap=1.5, min_len=3.0, max_len=10.0)
    assert len(merge_conversation([utt("A", 0, 1, order=0), utt("A", 1.2, 2, "슬픔", order=1)], rule)) == 2
    assert len(merge_conversation([utt("A", 0, 1, order=0), utt("A", 3.0, 4, order=1)], rule)) == 2
    assert len(merge_conversation([utt("A", 0, 6, order=0), utt("A", 6.5, 11, order=1)], rule)) == 2
