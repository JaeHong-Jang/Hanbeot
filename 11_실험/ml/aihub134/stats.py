"""AI Hub 134 라벨 JSON 전수 집계. 데이터 카드(09_데이터/카드/aihub_134_감정자유대화.md)의 숫자를 다시 만든다.

사용: uv run python -m aihub134.stats <라벨 폴더> [<비교할 다른 split 라벨 폴더>]
예:   uv run python -m aihub134.stats ../../09_데이터/raw/sensitive/aihub_134_adult/Validation/02.라벨링데이터
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class LabelStats:
    files: int = 0
    record_seconds: float = 0.0
    speech_seconds: float = 0.0
    utterances: int = 0
    timed_utterances: int = 0  # 시작·끝 시각을 읽은 발화
    short_utterances: int = 0  # 1초 미만
    target: Counter[str] = field(default_factory=Counter)
    category: Counter[str] = field(default_factory=Counter)
    level: Counter[str] = field(default_factory=Counter)
    target_agree: int = 0  # 화자 표시 == 검수자 표시
    speaker_convs: int = 0
    single_label_speaker_convs: int = 0  # 대화 내내 라벨 하나인 화자-대화
    speakers: set[str] = field(default_factory=set)


def parse_seconds(value: str) -> float:
    """'1,001.22' 같은 천 단위 쉼표 표기를 처리한다 (1000초 이상 구간에서 쓰임)."""
    return float(value.replace(",", ""))


def iter_label_files(root: Path) -> list[Path]:
    return sorted(root.rglob("*.json"))


def add_file(stats: LabelStats, doc: dict) -> None:
    stats.files += 1
    stats.record_seconds += parse_seconds(doc["File"]["FileLength"])
    stats.speakers.update({doc["Speaker1"]["ID"], doc["Speaker2"]["ID"]})
    labels_by_speaker: dict[str, list[str]] = defaultdict(list)
    for utt in doc["Conversation"]:
        speaker_label = utt.get("SpeakerEmotionTarget", "")
        stats.utterances += 1
        stats.target[speaker_label] += 1
        stats.category[utt.get("SpeakerEmotionCategory", "")] += 1
        stats.level[utt.get("SpeakerEmotionLevel", "")] += 1
        stats.target_agree += speaker_label == utt.get("VerifyEmotionTarget")
        labels_by_speaker[utt["SpeakerNo"]].append(speaker_label)
        try:
            seconds = parse_seconds(utt["EndTime"]) - parse_seconds(utt["StartTime"])
        except (KeyError, ValueError):
            continue
        stats.timed_utterances += 1
        stats.speech_seconds += seconds
        stats.short_utterances += seconds < 1.0
    for labels in labels_by_speaker.values():
        stats.speaker_convs += 1
        stats.single_label_speaker_convs += len(set(labels)) == 1


def collect(root: Path) -> LabelStats:
    stats = LabelStats()
    for path in iter_label_files(root):
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        add_file(stats, doc)
    return stats


def report(stats: LabelStats) -> str:
    n = max(stats.utterances, 1)
    lines = [
        f"대화 {stats.files} / 녹음 {stats.record_seconds / 3600:.1f}h / 발화 {stats.speech_seconds / 3600:.1f}h"
        f" / 발화 수 {stats.utterances} / 화자 {len(stats.speakers)}",
        f"Target: {stats.target.most_common()}",
        f"Category: {stats.category.most_common()}",
        f"Level: {stats.level.most_common()}",
        f"화자=검수자 Target 일치 {stats.target_agree / n:.3f}",
        f"단일 라벨 화자-대화 {stats.single_label_speaker_convs / max(stats.speaker_convs, 1):.3f}",
        f"1초 미만 발화 {stats.short_utterances / max(stats.timed_utterances, 1):.3f}"
        f" (시각 없는 발화 {1 - stats.timed_utterances / n:.3f})",
    ]
    return "\n".join(lines)


def main(argv: list[str]) -> None:
    stats = collect(Path(argv[1]))
    print(report(stats))
    if len(argv) > 2:
        other = collect(Path(argv[2]))
        print(f"화자 중복(두 폴더): {len(stats.speakers & other.speakers)} / {len(stats.speakers)}")


if __name__ == "__main__":
    main(sys.argv)
