"""논문용 비교 실험 (E005): 감정 수(3·4·7)별 결과와, 분할 방식에 따른 점수 부풀림.

같은 동결 Whisper-large-v3 특징 + 층 가중합 MLP(ser.probe)를 쓴다.
  scheme  : 3극성 / 4감정(기쁨·화남·슬픔·없음) / 7감정을 train200 → test(화자 독립)로
  leak    : test 표본(화자 720명) 안에서 ① 구간 무작위 80:20 ② 화자 단위 80:20으로 나눠 7감정 WA·UA 비교.
            AI Hub 공식 91%·Son 2024 83.5%(분할 미상, 7감정 WA)를 어느 쪽 방식이 재현하는지 본다.
출력: 11_실험/runs/protocols/report.json
사용: python -m ser.protocols
"""

from __future__ import annotations

import json
from typing import Any

import numpy as np
import torch

from common.metrics import macro_f1, ua, wa
from ser.embed import RUNS, read_rows
from ser.probe import Split, predict, train

SEVEN = ("기쁨", "없음", "놀라움", "사랑스러움", "화남", "슬픔", "두려움")
FOUR = {"joy": 0, "anger": 1, "sad": 2, "neutral": 3}
OUT = RUNS.parent / "protocols"


def load_x(sample: str) -> torch.Tensor:
    return torch.from_numpy(np.load(RUNS / "whisper" / f"{sample}.npy", mmap_mode="r")[:])


def targets(rows: list[dict[str, Any]], scheme: str) -> np.ndarray:
    """라벨 정수. 4감정에 없는 감정은 −1(제외)."""
    if scheme == "7":
        return np.array([SEVEN.index(r["label7"]) for r in rows])
    if scheme == "4":
        return np.array([FOUR.get(r["label4"] or "", -1) for r in rows])
    return np.array([("neg", "neu", "pos").index(r["label"]) for r in rows])


def scores(y: np.ndarray, pred: np.ndarray) -> dict[str, float]:
    return {"UA": round(ua(y, pred), 4), "WA": round(wa(y, pred), 4), "macro_F1": round(macro_f1(y, pred), 4),
            "majority_WA": round(float(np.bincount(y).max() / len(y)), 4)}


def fit_eval(x_tr: torch.Tensor, y_tr: np.ndarray, x_dev: torch.Tensor, y_dev: np.ndarray, x_te: torch.Tensor,
             y_te: np.ndarray, n: int, device: torch.device) -> dict[str, float]:
    tr = Split(x=x_tr, y=torch.from_numpy(y_tr), rows=[])
    dv = Split(x=x_dev, y=torch.from_numpy(y_dev), rows=[])
    model, _ = train(tr, dv, "mlp", device, n_classes=n)
    return scores(y_te, predict(model, x_te, device).argmax(1))


def run_schemes(device: torch.device) -> dict[str, Any]:
    rows = {s: read_rows(s) for s in ("train200", "dev", "test")}
    xs = {s: load_x(s) for s in rows}
    out = {}
    for scheme, n in (("3", 3), ("4", 4), ("7", 7)):
        ys = {s: targets(rows[s], scheme) for s in rows}
        keep = {s: ys[s] >= 0 for s in rows}
        out[scheme] = fit_eval(xs["train200"][torch.from_numpy(keep["train200"])], ys["train200"][keep["train200"]],
                               xs["dev"][torch.from_numpy(keep["dev"])], ys["dev"][keep["dev"]],
                               xs["test"][torch.from_numpy(keep["test"])], ys["test"][keep["test"]], n, device)
        out[scheme]["n_test"] = int(keep["test"].sum())
    return out


def run_leak(device: torch.device) -> dict[str, Any]:
    rows = read_rows("test")
    x, y = load_x("test"), targets(rows, "7")
    rng = np.random.default_rng(134)
    speakers = sorted({r["speaker_id"] for r in rows})
    held = set(rng.permutation(speakers)[: len(speakers) // 5])
    splits = {
        "random_segment": rng.random(len(rows)) < 0.2,
        "speaker_independent": np.array([r["speaker_id"] in held for r in rows]),
    }
    out = {}
    for name, is_test in splits.items():
        tr_idx = np.flatnonzero(~is_test)
        dev_idx, fit_idx = tr_idx[: len(tr_idx) // 20], tr_idx[len(tr_idx) // 20:]
        te_idx = np.flatnonzero(is_test)
        out[name] = fit_eval(x[fit_idx], y[fit_idx], x[dev_idx], y[dev_idx], x[te_idx], y[te_idx], 7, device)
    return out


def main() -> None:
    device = torch.device("cuda")
    report = {"schemes_speaker_independent": run_schemes(device), "leak_7class_within_test": run_leak(device)}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
