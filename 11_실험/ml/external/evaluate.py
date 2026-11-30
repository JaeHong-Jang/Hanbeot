"""외부 표준 평가 (마스터 플랜 S8, 05_리서치 F §3).

두 가지를 잰다.
  zeroshot : 134로 학습한 우리 SER(Whisper + LoRA, E001)을 그대로 외부 코퍼스 3pol에 적용
             (교차 코퍼스, 한국어 → 한국어/영어)
  probe    : 같은 레시피(동결 Whisper-large-v3 층 가중합 + MLP, E001 §2-1)를 외부 코퍼스 학습 분할로 학습하고
             그 코퍼스의 표준 시험으로 잰다. 선행 연구와 같은 프로토콜로 비교하기 위한 것.
             --protocol loso    : fold 하나씩 빼며 학습·시험
                                  (KEMDy19 화자 40겹 = Hyeon 2024 UA 66.3 비교, KEMDy20 세션 40겹)
             --protocol official: manifest의 split(train/dev/test) 그대로
                                  (MSP-Podcast Test1 = Tompkins UA 51.4/53.6 비교)
보고: UA(주지표), WA, macro-F1, 화자 부트스트랩 95% CI. LOSO는 전체 모은 UA와 fold별 UA 평균을 함께(논문마다 다름).

예상 시간(RTX 5080, 원본이 SSD일 때): KEMDy 1만 발화 기준 zeroshot 약 3분, probe 특징 추출 약 3분 + 40겹 학습 약 10분.
MSP-Podcast 약 8만 구간이면 특징 추출 약 15~25분, 학습 약 3분.

사용:
  python -m external.evaluate zeroshot --name kemdy20_zeroshot \
      --manifest 09_데이터/interim/kemdy20/manifest_3pol.jsonl.gz
  python -m external.evaluate probe --protocol loso --name kemdy19_4c \
      --manifest 09_데이터/interim/kemdy19/manifest_4class.jsonl.gz
  python -m external.evaluate probe --protocol official --name msp_3pol \
      --manifest 09_데이터/interim/msp_podcast/manifest_3pol.jsonl.gz
출력: 11_실험/runs/external/<name>/report.json (+ 특징 캐시 whisper.npy)
"""

from __future__ import annotations

import argparse
import json
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np

from common.metrics import macro_f1, speaker_bootstrap_ua, ua, wa
from external.common import REPO, read_manifest

OUT = REPO / "11_실험" / "runs" / "external"
LABEL_ORDER = {"3pol": ("neg", "neu", "pos"), "4class": ("happy", "angry", "sad", "neutral")}


class Fold(NamedTuple):
    train: np.ndarray  # 행 번호
    dev: np.ndarray
    test: np.ndarray


def label_ids(rows: Sequence[dict[str, Any]]) -> tuple[np.ndarray, tuple[str, ...]]:
    scheme = rows[0]["label_scheme"]
    order = LABEL_ORDER[scheme]
    return np.array([order.index(r["label"]) for r in rows]), order


def scores(y: np.ndarray, pred: np.ndarray, speakers: np.ndarray) -> dict[str, Any]:
    low, high = speaker_bootstrap_ua(y, pred, speakers)
    return {"n": int(len(y)), "UA": round(ua(y, pred), 4), "UA_CI95": [round(low, 4), round(high, 4)],
            "WA": round(wa(y, pred), 4), "macro_F1": round(macro_f1(y, pred), 4),
            "majority_WA": round(float(np.bincount(y).max() / len(y)), 4)}


def loso_folds(rows: Sequence[dict[str, Any]], dev_share: float = 0.1, seed: int = 134) -> list[Fold]:
    """fold 값 하나씩 시험으로. 나머지 fold 중 dev_share만큼을 조기 종료용 dev로."""
    groups = np.array([r["fold"] for r in rows])
    rng = np.random.default_rng(seed)
    folds = []
    for held in sorted(set(groups)):
        rest = sorted(set(groups) - {held})
        dev_groups = set(rng.permutation(rest)[: max(1, int(len(rest) * dev_share))])
        is_dev = np.isin(groups, list(dev_groups))
        folds.append(Fold(train=np.flatnonzero((groups != held) & ~is_dev), dev=np.flatnonzero(is_dev),
                          test=np.flatnonzero(groups == held)))
    return folds


def official_fold(rows: Sequence[dict[str, Any]]) -> Fold:
    split = np.array([r["split"] for r in rows])
    return Fold(train=np.flatnonzero(split == "train"), dev=np.flatnonzero(split == "dev"),
                test=np.flatnonzero(split == "test"))


def extract_features(rows: list[dict[str, Any]], cache: Path, batch: int = 32, workers: int = 8) -> np.ndarray:
    """동결 Whisper-large-v3 층별 평균 특징 (N, 33, 1280) fp16. 캐시가 있으면 읽는다."""
    if cache.exists():
        return np.load(cache)
    import torch
    from torch.utils.data import DataLoader

    from ser.embed import SegmentSet, WhisperEncoder, collate

    encoder = WhisperEncoder("openai/whisper-large-v3", torch.device("cuda"))
    loader = DataLoader(SegmentSet(rows), batch_size=batch, num_workers=workers, collate_fn=collate)
    feats = np.concatenate([encoder(part.waves).to(torch.float16).cpu().numpy() for part in loader])
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.save(cache, feats)
    return feats


def run_probe(rows: list[dict[str, Any]], feats: np.ndarray, folds: list[Fold]) -> tuple[np.ndarray, list[float]]:
    """fold마다 ser.probe 레시피로 학습 → 시험 행 예측. (전체 예측, fold별 UA)."""
    import torch

    from ser.probe import Split, predict, train

    y, order = label_ids(rows)
    x = torch.from_numpy(feats)
    pred = np.full(len(rows), -1)
    per_fold = []
    device = torch.device("cuda")
    for fold in folds:
        def split(index: np.ndarray) -> Split:
            return Split(x=x[torch.from_numpy(index)], y=torch.from_numpy(y[index]), rows=[])
        model, _ = train(split(fold.train), split(fold.dev), "mlp", device, n_classes=len(order))
        pred[fold.test] = predict(model, x[torch.from_numpy(fold.test)], device).argmax(1)
        per_fold.append(ua(y[fold.test], pred[fold.test]))
    return pred, per_fold


def run_zeroshot(rows: list[dict[str, Any]], adapter_dir: Path) -> np.ndarray:
    """134 LoRA SER(neg, neu, pos 순서)의 예측. manifest는 3pol이어야 한다."""
    import torch
    from peft import PeftModel

    from ser.finetune import SerHead, load_encoder, predict

    extractor, base = load_encoder(rank=32)
    encoder = PeftModel.from_pretrained(base.get_base_model(), adapter_dir / "adapter").cuda()
    head = SerHead(encoder.config.encoder_layers + 1, encoder.config.d_model).cuda()
    head.load_state_dict(torch.load(adapter_dir / "head.pt"))
    return np.asarray(predict(encoder, head, extractor, rows, torch.device("cuda")).argmax(1))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=["zeroshot", "probe"])
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--protocol", choices=["loso", "official"], default="loso")
    parser.add_argument("--adapter", type=Path, default=REPO / "11_실험" / "runs" / "finetune" / "whisper_lora_r32")
    args = parser.parse_args()
    manifest = args.manifest if args.manifest.is_absolute() else REPO / args.manifest
    rows = read_manifest(manifest)
    y, order = label_ids(rows)
    speakers = np.array([r["speaker_id"] for r in rows])
    out = OUT / args.name
    started = time.time()
    report: dict[str, Any] = {"mode": args.mode, "manifest": str(args.manifest), "labels": list(order)}
    if args.mode == "zeroshot":
        if order != LABEL_ORDER["3pol"]:
            raise SystemExit("zeroshot은 3pol manifest만 된다(134 모델이 neg/neu/pos를 낸다)")
        pred = run_zeroshot(rows, args.adapter)
        report["all"] = scores(y, pred, speakers)
    else:
        folds = loso_folds(rows) if args.protocol == "loso" else [official_fold(rows)]
        feats = extract_features(rows, out / "whisper.npy")
        pred, per_fold = run_probe(rows, feats, folds)
        tested = pred >= 0
        report |= {"protocol": args.protocol, "folds": len(folds),
                   "all": scores(y[tested], pred[tested], speakers[tested]),
                   "per_fold_UA_mean": round(float(np.mean(per_fold)), 4)}
    report["minutes"] = round((time.time() - started) / 60, 1)
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
