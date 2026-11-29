"""M9 학습·평가 표 만들기: fit(무게·문턱 학습)과 test(한 번 판정)의 축소어 응답 위치 턴.

대상 턴 (설계 §4.4·M7, 134에는 물음표가 1%뿐이라 아래로 정의):
  ① 직전 구간이 상대 화자(턴 첫머리)
  ② 첫 3어절 안에 대답형 축소어: 괜찮(꾸밈형 괜찮은/을 제외)·아니(야/에요/요)·그냥·별로·됐어·몰라·모르겠
  "괜찮"만으로는 calib_b+test에 717턴뿐이라 축소어 전체로 넓히고, "괜찮" 턴은 따로 보고한다(cue 필드).
학습 묶음(fit) = calib_b + dev 화자. dev는 SER 조기 종료에만 썼다. 판정은 test 화자로 한 번.
라벨: 그 구간의 자기보고 부정(neg). 134 라벨은 대화 단위라 맥락만으로도 맞힐 수 있음
→ train에서 목소리 기여를 따로 잰다.

단계:
  prosody : 대상 턴 + 같은 화자 직전 2구간(평활) + 다른 대화의 기준선 구간(최대 30개)의 운율 → z 점수·VLI (CPU)
  models  : 텍스트 모델 P_neg(대상·직전 10구간 → P_nonneg_text, ctx_neg) + SER p_neg(보정, 1.5초 이상) (GPU)
정답 전사를 쓴다(서비스 STT 전사로 다시 하는 것은 남은 일, 설계 §4.3).

출력: 09_데이터/processed/aihub134_v2/mismatch/{fit,test}.jsonl.gz
사용: python -m mismatch.build --stage prosody ; python -m mismatch.build --stage models --ser <finetune 이름>
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import random
import re
from collections import defaultdict
from collections.abc import Iterable, Mapping
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from aihub134.split import split_calib
from mismatch.prosody import FEATURES, extract
from ser.audio import read_segment

REPO = Path(__file__).resolve().parents[3]
V2 = REPO / "09_데이터" / "processed" / "aihub134_v2"
OUT = V2 / "mismatch"
RULES = REPO / "10_구현" / "apps" / "api" / "app" / "domain" / "rules.yaml"  # 데이터로만 읽는다(코드 import 아님)
CUES = {
    "괜찮": re.compile(r"^괜찮(?![은을])"),
    "아니": re.compile(r"^아니(야|에요|요)?[.,]?$"),
    "그냥": re.compile(r"^그냥"),
    "별로": re.compile(r"^별로"),
    "됐어": re.compile(r"^됐(어|어요)"),
    "몰라": re.compile(r"^(몰라|모르겠)"),
}
JONDAE = re.compile(r"(요|니다|니까|세요|죠|십시오)[.?!~]*$")
BASELINE_MAX = 30
CONTEXT_SEGMENTS = 10
PROSODY_KEYS = ("response_delay", "pause_ratio", "speech_rate", "loudness", "f0", "f0_range", "strain")
SHORT_KEYS = ("response_delay", "duration", "final_lengthening", "loudness")


def target_cue(text: str) -> str | None:
    """첫 3어절에서 처음 맞는 축소어 이름. 없으면 None."""
    for word in text.split()[:3]:
        for name, pattern in CUES.items():
            if pattern.match(word):
                return name
    return None


def speech_level(text: str) -> str:
    words = text.split()
    return "jondaemal" if words and JONDAE.search(words[-1]) else "banmal"


def load_rows(speakers: set[str]) -> dict[str, list[dict[str, Any]]]:
    """대상 화자가 나오는 대화의 모든 구간(양쪽 화자) → 대화별 순서 목록."""
    convs: dict[str, list[dict[str, Any]]] = defaultdict(list)
    with gzip.open(V2 / "manifest.jsonl.gz", "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            if row["speaker_id"] in speakers or row["partner_id"] in speakers:
                convs[row["conv_id"]].append(row)
    for rows in convs.values():
        rows.sort(key=lambda r: r["seg_index"])
    return convs


def response_delay(row: Mapping[str, Any], prev: Mapping[str, Any] | None) -> float:
    if prev is None or prev["speaker_id"] == row["speaker_id"]:
        return math.nan
    return max(row["start"] - prev["end"], 0.0)


def select(convs: Mapping[str, list[dict[str, Any]]], split_of: Mapping[str, str]) -> list[dict[str, Any]]:
    """대상 턴 + 평활용 직전 2구간 id + 맥락 텍스트 구간 id."""
    targets = []
    for rows in convs.values():
        for index, row in enumerate(rows):
            prev = rows[index - 1] if index else None
            if row["speaker_id"] not in split_of or prev is None or prev["speaker_id"] == row["speaker_id"]:
                continue
            cue = target_cue(row["text"] or "")
            if cue is None:
                continue
            earlier = rows[max(index - CONTEXT_SEGMENTS, 0):index]
            own = [r for r in earlier if r["speaker_id"] == row["speaker_id"]]
            targets.append({"row": row, "cue": cue, "split": split_of[row["speaker_id"]],
                            "delay": response_delay(row, prev),
                            "smooth_ids": [r["id"] for r in own[-2:]], "context_ids": [r["id"] for r in own]})
    return targets


def baseline_rows(convs: Mapping[str, list[dict[str, Any]]], targets: Iterable[Mapping[str, Any]],
                  seed: int) -> dict[str, list[dict[str, Any]]]:
    """화자마다 대상 대화가 아닌 다른 대화의 1초 이상 구간 최대 30개(+ 응답 지연)."""
    target_convs = defaultdict(set)
    for item in targets:
        target_convs[item["row"]["speaker_id"]].add(item["row"]["conv_id"])
    pools: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rows in convs.values():
        for index, row in enumerate(rows):
            spk = row["speaker_id"]
            if spk in target_convs and row["conv_id"] not in target_convs[spk] and row["duration"] >= 1.0:
                pools[spk].append({**row, "_delay": response_delay(row, rows[index - 1] if index else None)})
    rng = random.Random(seed)
    return {spk: rng.sample(rows, min(BASELINE_MAX, len(rows))) for spk, rows in pools.items()}


def prosody_job(row: Mapping[str, Any]) -> tuple[str, dict[str, float]]:
    """한 구간 운율. 읽기·분석이 실패하면 NaN(집단 평균으로 메움)."""
    try:
        return row["id"], extract(read_segment(row, max_sec=20.0), row["text"] or "")
    except (ValueError, IndexError, RuntimeError):
        return row["id"], {name: math.nan for name in FEATURES} | {"duration": row["duration"]}


def compute_prosody(rows: list[dict[str, Any]], workers: int) -> dict[str, dict[str, float]]:
    unique = list({row["id"]: row for row in rows}.values())
    with Pool(workers) as pool:
        return dict(pool.imap_unordered(prosody_job, unique, chunksize=16))


def stats(values: list[float]) -> tuple[float, float, int]:
    arr = np.array([v for v in values if not math.isnan(v)])
    if len(arr) == 0:
        return math.nan, math.nan, 0
    return float(arr.mean()), float(arr.std() + 1e-6), len(arr)


def shrunk_z(value: float, personal: tuple[float, float, int], group: tuple[float, float, int], n0: int) -> float:
    """설계 §4.2 수축 추정 μ = (n·μ_개인 + n0·μ_집단)/(n+n0), 분산도 같은 방식."""
    if math.isnan(value) or math.isnan(group[0]):
        return 0.0
    mean_p, std_p, n = personal
    if n == 0:
        mean, var = group[0], group[1] ** 2
    else:
        mean = (n * mean_p + n0 * group[0]) / (n + n0)
        var = (n * std_p ** 2 + n0 * group[1] ** 2) / (n + n0)
    return (value - mean) / math.sqrt(max(var, 1e-6))


def build_prosody(seed: int, workers: int) -> None:
    rules = yaml.safe_load(RULES.read_text(encoding="utf-8"))
    splits = json.loads((REPO / "09_데이터" / "interim" / "aihub134" / "splits.json").read_text(encoding="utf-8"))
    halves = split_calib(splits, seed)
    split_of = {spk: "fit" for spk, half in halves.items() if half == "calib_b"}
    split_of |= {spk: "fit" for spk, row in splits.items() if row["split"] == "dev"}
    split_of |= {spk: "test" for spk, row in splits.items() if row["split"] == "test"}
    convs = load_rows(set(split_of))
    by_id = {row["id"]: row for rows in convs.values() for row in rows}
    targets = select(convs, split_of)
    bases = baseline_rows(convs, targets, seed)
    smooth = [by_id[i] for t in targets for i in t["smooth_ids"]]
    all_rows = [t["row"] for t in targets] + smooth + [r for rows in bases.values() for r in rows]
    print(f"targets {len(targets)}, prosody rows {len(all_rows)}", flush=True)
    feats = compute_prosody(all_rows, workers)
    delays = {r["id"]: r["_delay"] for rows in bases.values() for r in rows}
    group_vals: dict[tuple[str, str, str], dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    personal_vals: dict[tuple[str, str], dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for spk, rows in bases.items():
        for row in rows:
            level = speech_level(row["text"] or "")
            values = feats[row["id"]] | {"response_delay": delays[row["id"]]}
            for key in set(PROSODY_KEYS) | set(SHORT_KEYS):
                group_vals[(row["gender"], row["age"], level)][key].append(values[key])
                personal_vals[(spk, level)][key].append(values[key])
    n0 = rules["mismatch_baseline_n0"]
    vli_w, short_w = rules["mismatch_vli_weights"], rules["mismatch_vli_short_weights"]
    sign = {"response_delay": 1, "pause_ratio": 1, "speech_rate": -1, "loudness": -1, "f0": -1,
            "f0_range": rules["mismatch_s_u_initial"], "strain": 1, "duration": -1, "final_lengthening": 1}

    def zscores(row: Mapping[str, Any], delay: float) -> tuple[dict[str, float], bool]:
        level = speech_level(row["text"] or "")
        values = feats[row["id"]] | {"response_delay": delay}
        group = group_vals[(row["gender"], row["age"], level)]
        personal = personal_vals[(row["speaker_id"], level)]
        has_level = len(personal["loudness"]) > 0
        keys = set(PROSODY_KEYS) | set(SHORT_KEYS)
        return {k: shrunk_z(values[k], stats(personal[k]), stats(group[k]), n0) for k in keys}, has_level

    def vli_of(z: Mapping[str, float]) -> float:
        return sum(vli_w[k] * sign[k] * z[k] for k in PROSODY_KEYS)

    OUT.mkdir(parents=True, exist_ok=True)
    out_rows: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in targets:
        row = item["row"]
        z, has_level = zscores(row, item["delay"])
        previous = [vli_of(zscores(by_id[i], math.nan)[0]) for i in item["smooth_ids"]]
        vli_t = vli_of(z)
        vli = 0.6 * vli_t + 0.4 * float(np.mean(previous)) if previous else vli_t
        out_rows[item["split"]].append({
            "id": row["id"], "speaker_id": row["speaker_id"], "conv_id": row["conv_id"], "split": item["split"],
            "dataset": "adult" if row["source"].endswith("adult") else "teen", "label": row["label"],
            "neg": int(row["label"] == "neg"), "cue": item["cue"], "text": row["text"], "duration": row["duration"],
            "level": speech_level(row["text"] or ""), "has_level_baseline": has_level,
            "z": {k: round(v, 4) for k, v in z.items()}, "vli": round(vli, 4), "vli_t": round(vli_t, 4),
            "vli_short": round(sum(short_w[k] * sign[k] * z[k] for k in SHORT_KEYS), 4),
            "raw": {k: (None if math.isnan(feats[row["id"]][k]) else round(feats[row["id"]][k], 4)) for k in FEATURES},
            "context_ids": item["context_ids"],
        })
    for split, rows in out_rows.items():
        with gzip.open(OUT / f"{split}.jsonl.gz", "wt", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        neg = sum(r["neg"] for r in rows)
        print(f"{split}: {len(rows)} targets, neg {neg} ({neg / max(len(rows), 1):.1%})", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=["prosody", "models"], required=True)
    parser.add_argument("--seed", type=int, default=134)
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument("--ser", default="whisper_lora_r32")
    args = parser.parse_args()
    if args.stage == "prosody":
        build_prosody(args.seed, args.workers)
    else:
        from mismatch.models import add_model_scores

        add_model_scores(None if args.ser == "none" else args.ser)


if __name__ == "__main__":
    main()
