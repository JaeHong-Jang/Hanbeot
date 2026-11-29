"""대화 짝(연결 성분) 단위 화자 독립 분할.

공식 Training/Validation은 화자가 겹치므로 쓰지 않는다. 같은 대화에 나온 두 화자를 잇는 그래프의
연결 성분을 한 split에 통째로 넣는다(상대 목소리 누화까지 차단).

입력: 09_데이터/interim/aihub134/{conversations.jsonl.gz, speakers.jsonl}
출력: 09_데이터/interim/aihub134/splits.json, split_report.json
사용: python -m aihub134.split [--seed 134]
"""

from __future__ import annotations

import argparse
import gzip
import json
import random
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path

DEFAULT_RATIOS = {"test": 0.075, "calib": 0.075, "dev": 0.05, "train": 0.80}


class UnionFind:
    def __init__(self) -> None:
        self.parent: dict[str, str] = {}

    def find(self, node: str) -> str:
        self.parent.setdefault(node, node)
        root = node
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[node] != root:  # 경로 압축
            self.parent[node], node = root, self.parent[node]
        return root

    def union(self, left: str, right: str) -> None:
        self.parent[self.find(left)] = self.find(right)


def components(pairs: Sequence[tuple[str, str]]) -> dict[str, list[str]]:
    """화자 쌍 목록 → 성분 대표 → 화자 목록."""
    uf = UnionFind()
    for left, right in pairs:
        uf.union(left, right)
    groups: dict[str, list[str]] = defaultdict(list)
    for node in uf.parent:
        groups[uf.find(node)].append(node)
    return {root: sorted(members) for root, members in groups.items()}


def assign_components(groups: Mapping[str, list[str]], ratios: Mapping[str, float], seed: int) -> dict[str, str]:
    """성분을 seed로 섞은 뒤, 화자 수 기준 목표 비율을 앞 split부터 채운다. 화자 → split."""
    if abs(sum(ratios.values()) - 1.0) > 1e-9:
        raise ValueError("ratios 합은 1이어야 한다")
    roots = sorted(groups)
    random.Random(seed).shuffle(roots)
    total = sum(len(groups[root]) for root in roots)
    targets = {name: ratio * total for name, ratio in ratios.items()}
    filled: Counter[str] = Counter()
    names = list(ratios)
    assignment: dict[str, str] = {}
    split_idx = 0  # 지금 채우는 split의 위치
    for root in roots:
        while split_idx < len(names) - 1 and filled[names[split_idx]] >= targets[names[split_idx]]:
            split_idx += 1
        name = names[split_idx]
        for speaker in groups[root]:
            assignment[speaker] = name
        filled[name] += len(groups[root])
    return assignment


CALIB_HALVES = {"calib_a": 0.5, "calib_b": 0.5}  # a = 온도 보정·판정보류(S7), b = M9 무게·문턱(설계 v1.2 §4.4)


def split_calib(splits: Mapping[str, Mapping[str, str]], seed: int) -> dict[str, str]:
    """calib 화자 → calib_a | calib_b. 성분(대화 짝)을 쪼개지 않는다. seed가 같으면 결과가 같다.

    splits는 splits.json 형식(화자 → {"split", "component"}). 합격 판정은 test에서만 한다.
    """
    groups: dict[str, list[str]] = defaultdict(list)
    for speaker, row in splits.items():
        if row["split"] == "calib":
            groups[row["component"]].append(speaker)
    return assign_components({root: sorted(members) for root, members in groups.items()}, CALIB_HALVES, seed)


def read_jsonl_gz(path: Path) -> list[dict]:
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle]


def build_splits(interim: Path, seed: int) -> dict:
    conversations = read_jsonl_gz(interim / "conversations.jsonl.gz")
    speakers = {row["speaker_id"]: row for row in map(json.loads, (interim / "speakers.jsonl").open(encoding="utf-8"))}
    result: dict[str, dict] = {}
    report: dict[str, dict] = {}
    for dataset in ("adult", "teen"):
        pairs = [tuple(conv["speaker_ids"]) for conv in conversations if conv["dataset"] == dataset]
        groups = components(pairs)
        assignment = assign_components(groups, DEFAULT_RATIOS, seed)
        component_of = {speaker: root for root, members in groups.items() for speaker in members}
        for speaker, split in assignment.items():
            result[speaker] = {"split": split, "component": component_of[speaker]}
        per_split: dict[str, dict] = {}
        for split in DEFAULT_RATIOS:
            members = [s for s, name in assignment.items() if name == split]
            convs = [c for c in conversations if c["dataset"] == dataset and assignment[c["speaker_ids"][0]] == split]
            per_split[split] = {
                "speakers": len(members),
                "conversations": len(convs),
                "hours": round(sum(c["file_seconds"] for c in convs) / 3600, 1),
                "gender": dict(Counter(speakers[s]["gender"] for s in members)),
                "age": dict(sorted(Counter(speakers[s]["age"] for s in members).items())),
            }
        sizes = Counter(len(m) for m in groups.values())
        report[dataset] = {"components": len(groups), "component_sizes": dict(sorted(sizes.items())),
                           "splits": per_split}
    return {"splits": result, "report": report}


def check_disjoint(conversations: Sequence[dict], splits: Mapping[str, dict]) -> int:
    """두 화자가 다른 split에 있는 대화 수(0이어야 한다)."""
    return sum(1 for c in conversations if splits[c["speaker_ids"][0]]["split"] != splits[c["speaker_ids"][1]]["split"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--seed", type=int, default=134)
    args = parser.parse_args()
    interim = args.repo / "09_데이터" / "interim" / "aihub134"
    built = build_splits(interim, args.seed)
    leaks = check_disjoint(read_jsonl_gz(interim / "conversations.jsonl.gz"), built["splits"])
    built["report"]["cross_split_conversations"] = leaks
    built["report"]["seed"] = args.seed
    (interim / "splits.json").write_text(json.dumps(built["splits"], ensure_ascii=False), encoding="utf-8")
    (interim / "split_report.json").write_text(json.dumps(built["report"], ensure_ascii=False, indent=2),
                                               encoding="utf-8")
    print(json.dumps(built["report"], ensure_ascii=False, indent=2))
    if leaks:
        raise SystemExit(f"화자 독립 위반: 대화 {leaks}개")


if __name__ == "__main__":
    main()
