"""AI Hub 134 정리 규칙 테스트: 시각 파싱, 짝 단위 분할, 구간 병합."""

from aihub134.index import parse_seconds
from aihub134.segment import MergeRule, merge_conversation
from aihub134.split import assign_components, components, split_calib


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


def test_label_aware_breaks_on_label_change_gap_and_max_len() -> None:
    rule = MergeRule(max_gap=1.5, min_len=3.0, max_len=10.0, label_blind=False)
    assert len(merge_conversation([utt("A", 0, 1, order=0), utt("A", 1.2, 2, "슬픔", order=1)], rule)) == 2
    assert len(merge_conversation([utt("A", 0, 1, order=0), utt("A", 3.0, 4, order=1)], rule)) == 2
    assert len(merge_conversation([utt("A", 0, 6, order=0), utt("A", 6.5, 11, order=1)], rule)) == 2


def test_label_blind_ignores_label_change() -> None:
    """서비스처럼 라벨을 보지 않고 자른다: 감정이 바뀌어도 쉼이 짧으면 한 구간."""
    rows = [utt("A", 0, 1, order=0), utt("A", 1.2, 4.2, "슬픔", order=1)]
    segments = merge_conversation(rows, MergeRule())
    assert len(segments) == 1
    assert segments[0].n_targets == 2


def test_label_blind_majority_is_duration_weighted() -> None:
    rows = [utt("A", 0, 1, order=0), utt("A", 1.2, 4.2, "슬픔", order=1)]
    rows[1]["polarity"], rows[1]["label4"] = "neg", "sad"
    (segment,) = merge_conversation(rows, MergeRule())
    assert (segment.target, segment.polarity, segment.label4) == ("슬픔", "neg", "sad")
    assert abs(segment.label_purity - 0.75) < 1e-9


def test_label_blind_boundaries_do_not_depend_on_labels() -> None:
    """같은 시각 배치면 라벨을 바꿔도 구간 경계가 같아야 정답이 새지 않는다."""
    times = [(0, 1), (1.3, 2.5), (5.0, 6.0), (6.2, 9.0)]
    plain = [utt("A", start, end, order=order) for order, (start, end) in enumerate(times)]
    mixed = [
        utt("A", start, end, "슬픔" if order % 2 else "기쁨", order=order) for order, (start, end) in enumerate(times)
    ]
    def bounds(rows: list[dict]) -> list[tuple[float, float]]:
        return [(seg.start, seg.end) for seg in merge_conversation(rows, MergeRule())]
    assert bounds(plain) == bounds(mixed)


def test_split_calib_keeps_components_and_ignores_other_splits() -> None:
    splits = {f"s{idx}": {"split": "calib", "component": f"c{idx // 2}"} for idx in range(40)}
    splits["t0"] = {"split": "test", "component": "ct"}
    halves = split_calib(splits, seed=134)
    assert "t0" not in halves
    assert set(halves.values()) == {"calib_a", "calib_b"}
    for idx in range(0, 40, 2):  # 같은 성분의 두 화자는 같은 절반
        assert halves[f"s{idx}"] == halves[f"s{idx + 1}"]
    assert 15 <= sum(name == "calib_a" for name in halves.values()) <= 25
    assert split_calib(splits, seed=134) == halves
