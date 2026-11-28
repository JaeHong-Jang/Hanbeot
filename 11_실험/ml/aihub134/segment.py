"""같은 화자의 연속 발화를 3~10초 구간으로 묶고 학습용 manifest를 만든다.

왜: 134 라벨은 발화가 아니라 구간·대화 단위 기분에 가깝고, 1초 미만 발화가 25~44%다.
     한 문장씩이 아니라 "같은 사람이 이어서 말한 몇 초"를 한 샘플로 쓴다.

묶는 규칙 (설계값, 실험으로 조정):
  - 같은 대화, 같은 화자, 사이에 상대의 "긴" 발화가 없음. 상대의 짧은 맞장구(< partner_backchannel초,
    예: "네", "응")는 턴을 끊지 않는다(전화 대화는 맞장구가 잦아 이것 없이는 62%가 3초 미만, v1 실측)
  - 앞 발화 끝 ~ 다음 발화 시작 간격 ≤ max_gap
  - 화자 표시 감정(target)이 같음
  - 묶은 길이 ≤ max_len
  - min_len 미만이면 short=True로 표시만 하고 버리지 않는다(학습 때 결정)

문맥: 각 구간에 대화 안 순서(seg_index)와 직전 구간 id(prev_seg_id, 화자 무관)를 남겨
     "이전 몇 턴을 함께 보는" 문맥 모델 실험에 바로 쓴다.

입력: 09_데이터/interim/aihub134/{utterances.jsonl.gz, conversations.jsonl.gz, splits.json, speakers.jsonl}
출력: 09_데이터/processed/aihub134_v1/{manifest.jsonl.gz, segment_report.json}
사용: python -m aihub134.segment [--max-gap 1.5 --min-len 3 --max-len 10 --partner-backchannel 1.0]
"""

from __future__ import annotations

import argparse
import gzip
import json
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path

DATASET_SOURCE = {"adult": "aihub134_adult", "teen": "aihub134_teen"}


@dataclass(frozen=True)
class MergeRule:
    max_gap: float = 1.5
    min_len: float = 3.0
    max_len: float = 10.0
    partner_backchannel: float = 1.0  # 이보다 짧은 상대 발화는 턴을 끊지 않음


@dataclass
class Segment:
    conv_id: str
    speaker_id: str
    partner_id: str
    channel: int
    target: str
    polarity: str
    label4: str | None
    start: float
    end: float
    utt_ids: list[str] = field(default_factory=list)
    texts: list[str] = field(default_factory=list)
    levels: list[str] = field(default_factory=list)
    verify_all_agree: bool = True

    @property
    def duration(self) -> float:
        return self.end - self.start


def can_extend(segment: Segment, utt: Mapping, rule: MergeRule) -> bool:
    return (
        utt["speaker_id"] == segment.speaker_id
        and utt["target"] == segment.target
        and utt["start"] - segment.end <= rule.max_gap
        and utt["end"] - segment.start <= rule.max_len
    )


def new_segment(utt: Mapping) -> Segment:
    return Segment(
        conv_id=utt["conv_id"], speaker_id=utt["speaker_id"], partner_id=utt["partner_id"], channel=utt["channel"],
        target=utt["target"], polarity=utt["polarity"], label4=utt["label4"], start=utt["start"], end=utt["end"],
        utt_ids=[utt["utt_id"]], texts=[utt["text"]], levels=[utt["level"]], verify_all_agree=utt["verify_agrees"],
    )


def extend(segment: Segment, utt: Mapping) -> None:
    segment.end = max(segment.end, utt["end"])
    segment.utt_ids.append(utt["utt_id"])
    segment.texts.append(utt["text"])
    segment.levels.append(utt["level"])
    segment.verify_all_agree = segment.verify_all_agree and utt["verify_agrees"]


def partner_breaks(utterances: list[Mapping], speaker_id: str, rule: MergeRule) -> list[float]:
    """이 화자의 턴을 끊는 상대 발화(맞장구보다 긴 것)의 시작 시각 목록(정렬됨)."""
    return sorted(
        row["start"] for row in utterances
        if row["speaker_id"] != speaker_id and row["end"] - row["start"] >= rule.partner_backchannel
    )


def merge_speaker(own: list[Mapping], breaks: list[float], rule: MergeRule) -> list[Segment]:
    """한 화자의 발화(시간순) → 구간. 상대의 긴 발화가 사이에 시작하면 새 구간."""
    segments: list[Segment] = []
    break_idx = 0  # breaks에서 아직 지나지 않은 첫 위치
    for utt in own:
        crossed = False
        while break_idx < len(breaks) and breaks[break_idx] < utt["start"]:
            if segments and breaks[break_idx] >= segments[-1].end:
                crossed = True
            break_idx += 1
        if segments and not crossed and can_extend(segments[-1], utt, rule):
            extend(segments[-1], utt)
        else:
            segments.append(new_segment(utt))
    return segments


def merge_conversation(utterances: list[Mapping], rule: MergeRule) -> list[Segment]:
    """한 대화의 발화 → 두 화자의 구간을 시작 시각순으로 합친 목록."""
    ordered = sorted(utterances, key=lambda row: (row["start"], row["order"]))
    segments: list[Segment] = []
    for speaker_id in dict.fromkeys(row["speaker_id"] for row in ordered):
        own = [row for row in ordered if row["speaker_id"] == speaker_id]
        segments.extend(merge_speaker(own, partner_breaks(ordered, speaker_id, rule), rule))
    return sorted(segments, key=lambda seg: (seg.start, seg.channel))


def iter_conversations(utterance_path: Path) -> Iterator[list[dict]]:
    """utterances.jsonl.gz는 대화별로 연속 저장돼 있다 → 대화 단위로 묶어 내보낸다."""
    current: list[dict] = []
    with gzip.open(utterance_path, "rt", encoding="utf-8") as handle:
        for line in handle:
            utt = json.loads(line)
            if current and utt["conv_id"] != current[0]["conv_id"]:
                yield current
                current = []
            current.append(utt)
    if current:
        yield current


def manifest_rows(segments: list[Segment], conv: Mapping, splits: Mapping[str, dict], speakers: Mapping[str, dict],
                  rule: MergeRule) -> Iterable[dict]:
    audio_path = f"09_데이터/raw/sensitive/{conv['wav_path']}" if conv.get("wav_path") else None
    prev_id: str | None = None
    for seg_index, seg in enumerate(segments):
        seg_id = f"{seg.conv_id}_s{seg_index:04d}"
        speaker = speakers.get(seg.speaker_id, {})
        snr = conv["snr"][seg.channel] if conv.get("snr") else ""
        yield {
            "id": seg_id,
            "speaker_id": seg.speaker_id,
            "partner_id": seg.partner_id,
            "split": splits[seg.speaker_id]["split"],
            "label": seg.polarity,
            "label_scheme": "3pol",
            "label4": seg.label4,
            "label7": seg.target,
            "level": Counter(seg.levels).most_common(1)[0][0],
            "source": DATASET_SOURCE[conv["dataset"]],
            "license": "research-only",
            "target_kind": "self_report",
            "audio_path": audio_path,
            "channel": seg.channel,
            "start": round(seg.start, 3),
            "end": round(seg.end, 3),
            "duration": round(seg.duration, 3),
            "text": " ".join(t for t in seg.texts if t),
            "n_utts": len(seg.utt_ids),
            "short": seg.duration < rule.min_len,
            "verify_all_agree": seg.verify_all_agree,
            "conv_id": seg.conv_id,
            "seg_index": seg_index,
            "prev_seg_id": prev_id,
            "env": conv["env"],
            "snr": snr,
            "age": speaker.get("age", ""),
            "gender": speaker.get("gender", ""),
            "device": speaker.get("device", ""),
            "official_split": conv["official_split"],
        }
        prev_id = seg_id


def build(repo: Path, rule: MergeRule) -> dict:
    interim = repo / "09_데이터" / "interim" / "aihub134"
    out_dir = repo / "09_데이터" / "processed" / "aihub134_v1"
    out_dir.mkdir(parents=True, exist_ok=True)
    with gzip.open(interim / "conversations.jsonl.gz", "rt", encoding="utf-8") as handle:
        conversations = {row["conv_id"]: row for row in map(json.loads, handle)}
    splits = json.loads((interim / "splits.json").read_text(encoding="utf-8"))
    with open(interim / "speakers.jsonl", encoding="utf-8") as handle:
        speakers = {row["speaker_id"]: row for row in map(json.loads, handle)}
    counts: Counter[str] = Counter()
    hours: Counter[str] = Counter()
    labels: Counter[str] = Counter()
    durations: list[float] = []
    with gzip.open(out_dir / "manifest.jsonl.gz", "wt", encoding="utf-8") as out:
        for utterances in iter_conversations(interim / "utterances.jsonl.gz"):
            conv = conversations[utterances[0]["conv_id"]]
            segments = merge_conversation(utterances, rule)
            for row in manifest_rows(segments, conv, splits, speakers, rule):
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
                key = f"{conv['dataset']}/{row['split']}"
                counts[key] += 1
                hours[key] += row["duration"] / 3600
                labels[f"{conv['dataset']}/{row['label']}"] += 1
                counts["short"] += row["short"]
                counts["total"] += 1
                durations.append(row["duration"])
    durations.sort()
    report = {
        "rule": rule.__dict__,
        "segments": dict(counts),
        "hours": {k: round(v, 1) for k, v in hours.items()},
        "polarity": dict(labels),
        "duration_p25_p50_p75_p90": [round(durations[int(len(durations) * q)], 2) for q in (0.25, 0.5, 0.75, 0.9)],
        "short_ratio": round(counts["short"] / max(counts["total"], 1), 3),
    }
    (out_dir / "segment_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--max-gap", type=float, default=1.5)
    parser.add_argument("--min-len", type=float, default=3.0)
    parser.add_argument("--max-len", type=float, default=10.0)
    parser.add_argument("--partner-backchannel", type=float, default=1.0)
    args = parser.parse_args()
    report = build(args.repo, MergeRule(args.max_gap, args.min_len, args.max_len, args.partner_backchannel))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
