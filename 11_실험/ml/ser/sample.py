"""manifest v2 → SER 실험용 표본 manifest (마스터 플랜 S2: 200시간 학습 표본).

표본:
  train200 : train 3~10초 구간에서 성인·청소년 시간 비율대로 무작위 200시간
             (--train-hours 1000 → train1000만 만든다. 같은 seed의 섞은 순서 앞부분이라 train200을 포함한다)
  dev      : dev 3초 이상에서 성인 4,000 + 청소년 2,000
  calib_a  : calib 중 calib_a 화자(온도 보정·보류용), 3초 이상에서 성인 6,000 + 청소년 4,000
  test     : test 3초 이상 전부(합격 판정은 여기서 한 번)
calib_b(M9용)는 짧은 "괜찮" 턴이 필요해 따로 만든다(M9 단계).

입력: 09_데이터/processed/aihub134_v2/manifest.jsonl.gz, 09_데이터/interim/aihub134/splits.json
출력: 09_데이터/processed/aihub134_v2/samples/{train200,dev,calib_a,test}.jsonl.gz + sample_report.json
사용: python -m ser.sample [--seed 134 --train-hours 200]
"""

from __future__ import annotations

import argparse
import gzip
import json
import random
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Mapping
from pathlib import Path
from typing import Any

from aihub134.split import split_calib

REPO = Path(__file__).resolve().parents[3]
V2 = REPO / "09_데이터" / "processed" / "aihub134_v2"
MIN_SEC = 3.0
EVAL_COUNTS = {"dev": {"adult": 4000, "teen": 2000}, "calib_a": {"adult": 6000, "teen": 4000}}


def dataset_of(row: Mapping[str, Any]) -> str:
    return "adult" if row["source"].endswith("adult") else "teen"


def iter_long(path: Path, min_sec: float = MIN_SEC) -> Iterator[dict[str, Any]]:
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            if row["duration"] >= min_sec:
                yield row


def take_hours(rows: list[dict[str, Any]], hours: float, rng: random.Random) -> list[dict[str, Any]]:
    """무작위 순서로 hours시간이 찰 때까지 담는다."""
    shuffled = rows[:]
    rng.shuffle(shuffled)
    picked: list[dict[str, Any]] = []
    total = 0.0
    for row in shuffled:
        if total >= hours * 3600:
            break
        picked.append(row)
        total += row["duration"]
    return picked


def take_count(rows: list[dict[str, Any]], count: int, rng: random.Random) -> list[dict[str, Any]]:
    return rng.sample(rows, min(count, len(rows)))


def hours_share(pools: Mapping[str, list[dict[str, Any]]]) -> dict[str, float]:
    hours = {ds: sum(row["duration"] for row in rows) for ds, rows in pools.items()}
    total = sum(hours.values())
    return {ds: value / total for ds, value in hours.items()}


def build_samples(rows: Iterable[dict[str, Any]], calib_half: Mapping[str, str], seed: int,
                  train_hours: float) -> dict[str, list[dict[str, Any]]]:
    pools: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for row in rows:
        split = row["split"]
        if split == "calib":
            split = calib_half[row["speaker_id"]]
        pools[split][dataset_of(row)].append(row)
    rng = random.Random(seed)
    share = hours_share(pools["train"])
    samples = {
        f"train{int(train_hours)}": [row for ds in sorted(pools["train"]) for row in
                     take_hours(pools["train"][ds], train_hours * share[ds], rng)],
        "test": [row for ds in sorted(pools["test"]) for row in pools["test"][ds]],
    }
    for name, counts in EVAL_COUNTS.items():
        samples[name] = [row for ds in sorted(counts) for row in take_count(pools[name][ds], counts[ds], rng)]
    return samples


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "n": len(rows),
        "hours": round(sum(row["duration"] for row in rows) / 3600, 1),
        "speakers": len({row["speaker_id"] for row in rows}),
        "label": dict(Counter(row["label"] for row in rows)),
        "dataset": dict(Counter(dataset_of(row) for row in rows)),
    }


def write_jsonl_gz(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=134)
    parser.add_argument("--train-hours", type=float, default=200.0)
    args = parser.parse_args()
    splits = json.loads((REPO / "09_데이터" / "interim" / "aihub134" / "splits.json").read_text(encoding="utf-8"))
    calib_half = split_calib(splits, args.seed)
    samples = build_samples(iter_long(V2 / "manifest.jsonl.gz"), calib_half, args.seed, args.train_hours)
    out = V2 / "samples"
    out.mkdir(exist_ok=True)
    report = {}
    train_name = f"train{int(args.train_hours)}"
    if train_name != "train200":  # 평가 표본은 train200 때 만든 것을 그대로 둔다(난수 순서가 달라지므로)
        samples = {train_name: samples[train_name]}
    for name, rows in samples.items():
        write_jsonl_gz(out / f"{name}.jsonl.gz", rows)
        report[name] = summarize(rows)
    report_path = out / ("sample_report.json" if train_name == "train200" else f"sample_report_{train_name}.json")
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
