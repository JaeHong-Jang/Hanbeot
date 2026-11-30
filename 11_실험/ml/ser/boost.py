"""저장된 예측으로 바로 해 보는 개선 (E004): 치우침 보정, 목소리+글 결합, 앞선 발화 이어 보기.

모두 calib_a(보정용)에서만 값을 고르고 test는 판정 한 번.
앞선 발화 이어 보기는 test 안의 같은 화자·같은 대화의 **앞선** 구간만 쓴다(서비스에서도 가능한 인과적 방식).
그 무게 λ는 test 화자를 둘로 나눠 한쪽에서 고르고 다른 쪽에서 잰다.

입력: runs/finetune/<ser>/{calib_a,test}_probs.npy, runs/probe/text_klue/{calib_a,test}_probs.npy, 표본 manifest
출력: runs/boost/report.json
사용: python -m ser.boost [--ser whisper_lora_r32]
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from typing import Any

import numpy as np

from common.metrics import speaker_bootstrap_ua, ua
from ser.embed import RUNS, read_rows
from ser.probe import LABELS

ROOT = RUNS.parent


def labels(rows: list[dict[str, Any]]) -> np.ndarray:
    return np.array([LABELS.index(r["label"]) for r in rows])


BIAS_GRID = np.arange(-1.5, 1.51, 0.05)
LAMBDA_GRID = np.arange(0, 8.01, 0.25)


def fit_bias(logp: np.ndarray, y: np.ndarray, grid: np.ndarray = BIAS_GRID) -> np.ndarray:
    """클래스별 로그 편향 b(첫 클래스 0 고정)를 격자 탐색해 UA 최대화."""
    best, best_b = -1.0, np.zeros(3)
    for b1 in grid:
        for b2 in grid:
            b = np.array([0.0, b1, b2])
            score = ua(y, (logp + b).argmax(1))
            if score > best:
                best, best_b = score, b
    return best_b


def fit_fusion(features: np.ndarray, y: np.ndarray, steps: int = 2000, lr: float = 0.1) -> np.ndarray:
    """다항 로지스틱(소프트맥스) 결합, 클래스 가중. 반환 W (d+1, 3)."""
    x = np.hstack([features, np.ones((len(features), 1))])
    w = np.zeros((x.shape[1], 3))
    weight = (len(y) / (3 * np.bincount(y, minlength=3)))[y]
    onehot = np.eye(3)[y]
    for _ in range(steps):
        z = x @ w
        p = np.exp(z - z.max(1, keepdims=True))
        p /= p.sum(1, keepdims=True)
        w -= lr * (x.T @ ((p - onehot) * weight[:, None]) / len(y) + 1e-3 * np.r_[w[:-1], np.zeros((1, 3))])
    return w


def apply_fusion(w: np.ndarray, features: np.ndarray) -> np.ndarray:
    return np.hstack([features, np.ones((len(features), 1))]) @ w


def past_mean(rows: list[dict[str, Any]], logp: np.ndarray, k: int) -> tuple[np.ndarray, np.ndarray]:
    """같은 대화·같은 화자의 앞선 구간(최대 k개) 로그확률 평균과 존재 여부."""
    by_track: dict[tuple[str, str], list[int]] = defaultdict(list)
    for i, r in enumerate(rows):
        by_track[(r["conv_id"], r["speaker_id"])].append(i)
    mean = np.zeros_like(logp)
    has = np.zeros(len(rows), dtype=bool)
    for idx in by_track.values():
        idx.sort(key=lambda i: rows[i]["seg_index"])
        for pos, i in enumerate(idx):
            prev = idx[max(pos - k, 0):pos]
            if prev:
                mean[i], has[i] = logp[prev].mean(0), True
    return mean, has


def report(y: np.ndarray, pred: np.ndarray, rows: list[dict[str, Any]]) -> dict[str, Any]:
    speakers = np.array([r["speaker_id"] for r in rows])
    low, high = speaker_bootstrap_ua(y, pred, speakers, n_boot=500)
    adult = np.array([r["source"].endswith("adult") for r in rows])
    return {"UA": round(ua(y, pred), 4), "CI95": [round(low, 4), round(high, 4)],
            "UA_adult": round(ua(y[adult], pred[adult]), 4), "UA_teen": round(ua(y[~adult], pred[~adult]), 4)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ser", default="whisper_lora_r32")
    args = parser.parse_args()
    calib, test = read_rows("calib_a"), read_rows("test")
    y_cal, y_test = labels(calib), labels(test)
    ser_cal = np.log(np.clip(np.load(ROOT / "finetune" / args.ser / "calib_a_probs.npy"), 1e-8, 1))
    ser_test = np.log(np.clip(np.load(ROOT / "finetune" / args.ser / "test_probs.npy"), 1e-8, 1))
    txt_cal = np.log(np.clip(np.load(ROOT / "probe" / "text_klue" / "calib_a_probs.npy"), 1e-8, 1))
    txt_test = np.log(np.clip(np.load(ROOT / "probe" / "text_klue" / "test_probs.npy"), 1e-8, 1))
    out: dict[str, Any] = {"base_ser": report(y_test, ser_test.argmax(1), test)}
    bias = fit_bias(ser_cal, y_cal)
    out["ser_bias"] = report(y_test, (ser_test + bias).argmax(1), test) | {"bias": bias.round(2).tolist()}
    w = fit_fusion(np.hstack([ser_cal, txt_cal]), y_cal)
    fused_test = apply_fusion(w, np.hstack([ser_test, txt_test]))
    out["ser_text_fusion"] = report(y_test, fused_test.argmax(1), test)
    # 앞선 발화: 결합 점수의 로그확률을 이어 본다. λ는 test 화자 절반에서 고르고 나머지 절반에서 잰다.
    fused_logp = fused_test - np.log(np.exp(fused_test).sum(1, keepdims=True))
    speakers = sorted({r["speaker_id"] for r in test})
    half = set(np.random.default_rng(134).permutation(speakers)[: len(speakers) // 2])
    tune = np.array([r["speaker_id"] in half for r in test])
    for k in (1, 3, 5, 10):
        mean, has = past_mean(test, fused_logp, k)
        best_lam, best = 0.0, -1.0
        for lam in LAMBDA_GRID:
            score = ua(y_test[tune], (fused_logp + lam * mean * has[:, None])[tune].argmax(1))
            if score > best:
                best, best_lam = score, float(lam)
        pred = (fused_logp + best_lam * mean * has[:, None]).argmax(1)
        held = [r for r, t in zip(test, tune, strict=True) if not t]
        out[f"fusion+past{k}"] = report(y_test[~tune], pred[~tune], held)
        out[f"fusion+past{k}"] |= {"lambda": best_lam, "coverage": round(float(has.mean()), 3)}
    out["fusion_same_half_ref"] = report(y_test[~tune], fused_test[~tune].argmax(1),
                                         [r for r, t in zip(test, tune, strict=True) if not t])
    (ROOT / "boost").mkdir(exist_ok=True)
    (ROOT / "boost" / "report.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
