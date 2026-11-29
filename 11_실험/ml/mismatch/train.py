"""M9 결합기 학습·문턱 선택(fit) → test 한 번 판정 (설계 v1.2 §4.3~4.4, 평가-기준 G-C5′).

모델:
  start    : rules.yaml 출발값(학습 없음). 긴 턴 = full(L 없음 → no_ctx_model), 짧은 턴 = minimal
  learned  : 로지스틱 회귀. 긴 턴 [VLI, p_ser, ctx_neg, body, VLI×ctx_neg],
             짧은 턴 [VLI_short, ctx_neg, body, VLI_short×ctx_neg]
  no_voice : 목소리 항을 뺀 로지스틱 회귀 [ctx_neg, body] — G-C5′ ② 목소리 기여 비교군
공통: 전제 P_nonneg_text ≥ mismatch_p_nonneg_min(아니면 판정 없음 = 받아들임), 맥락 신호 없으면 M ≤ 0.55.
문턱: fit 성인에서 확인 ≤ 15%·적중률 ≥ 45%인 가장 낮은 문턱, 없으면 확인 10% 문턱. 같은 문턱으로 test 한 번.
보고: 기저율, 확인 비율, 적중률, 재현율, AUC, 성인/청소년/"괜찮" 턴,
      full − no_voice 적중률·AUC 차이의 화자 부트스트랩 95% CI.

출력: 11_실험/runs/mismatch/report.json
사용: python -m mismatch.train
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np
import yaml

from mismatch.build import RULES
from mismatch.models import SHORT_SEC, read_table

OUT = Path(__file__).resolve().parents[2] / "runs" / "mismatch"
MAX_CONFIRM = 0.15
MIN_CONFIRMS = 20
TARGET_HIT = 0.45
FALLBACK_CONFIRM = 0.10


class Fitted(NamedTuple):
    long_w: np.ndarray
    short_w: np.ndarray


def is_long(row: dict[str, Any]) -> bool:
    return bool(row["duration"] >= SHORT_SEC)


def p_ser_of(row: dict[str, Any]) -> float:
    """SER 점수가 없으면(판정보류·예비 분석) 0.5 = 정보 없음(설계 §4.3)."""
    return 0.5 if row["p_ser"] is None else float(row["p_ser"])


LONG_CUES = ("response_delay", "pause_ratio", "speech_rate", "loudness", "f0", "f0_range", "strain")
SHORT_CUES = ("response_delay", "duration", "final_lengthening", "loudness")
VARIANTS = ("vli", "cues", "cues_L", "no_voice", "no_voice_L")  # 목소리 없는 것 = 이름이 no_voice로 시작


def long_features(row: dict[str, Any], variant: str) -> list[float]:
    """긴 턴(≥ 1.5초) 입력. vli = 설계 §4.1 묶음 지수, cues = 운율 7개 각각(E002 뒤 v1.3 후보)."""
    context = [row["ctx_neg"], row["body"]]
    if variant == "no_voice":
        return context
    if variant == "no_voice_L":
        return context + [row["hidden_neg_text"]]
    if variant == "vli":
        return [row["vli"], p_ser_of(row), *context, row["vli"] * row["ctx_neg"]]
    cues = [row["z"][k] for k in LONG_CUES] + [p_ser_of(row), *context]
    return cues + [row["hidden_neg"]] if variant == "cues_L" else cues


def short_features(row: dict[str, Any], variant: str) -> list[float]:
    """짧은 턴 입력: SER 없음."""
    context = [row["ctx_neg"], row["body"]]
    if variant == "no_voice":
        return context
    if variant == "no_voice_L":
        return context + [row["hidden_neg_text"]]
    if variant == "vli":
        return [row["vli_short"], *context, row["vli_short"] * row["ctx_neg"]]
    cues = [row["z"][k] for k in SHORT_CUES] + context
    return cues + [row["hidden_neg"]] if variant == "cues_L" else cues


def fit_logistic(x: np.ndarray, y: np.ndarray, l2: float = 1e-2, steps: int = 3000, lr: float = 0.1) -> np.ndarray:
    """절편 포함 L2 로지스틱 회귀(경사 하강). 반환 [w..., b]."""
    xb = np.hstack([x, np.ones((len(x), 1))])
    w = np.zeros(xb.shape[1])
    for _ in range(steps):
        p = 1 / (1 + np.exp(-xb @ w))
        grad = xb.T @ (p - y) / len(y) + l2 * np.r_[w[:-1], 0.0]
        w -= lr * grad
    return w


def logit_of(w: np.ndarray, features: Sequence[float]) -> float:
    return float(np.dot(w[:-1], features) + w[-1])


def context_signal(row: dict[str, Any], ctx_min: float) -> bool:
    return row["ctx_neg"] >= ctx_min or row["body"] == 1


def cap(m: float, row: dict[str, Any], rules: dict[str, Any]) -> float:
    return m if context_signal(row, rules["mismatch_ctx_neg_min"]) else min(m, rules["mismatch_cap_no_context"])


def start_logit(row: dict[str, Any], rules: dict[str, Any]) -> float:
    """rules.yaml 출발값. 대상 턴은 모두 축소어 = 1."""
    if is_long(row):
        w = rules["mismatch_weight_sets"]["no_ctx_model"]
        vli = row["vli"] if row["has_level_baseline"] else 0.0
        return (w["w_v"] * vli + w["w_s"] * p_ser_of(row) + w["w_c"] * row["ctx_neg"] + w["w_m"]
                + w["w_b"] * row["body"] + w["w_vc"] * vli * row["ctx_neg"] + w["b"])
    w = rules["mismatch_weight_sets"]["minimal"]
    vli = row["vli_short"] if row["has_level_baseline"] else 0.0
    return (w["w_v"] * vli + w["w_c"] * row["ctx_neg"] + w["w_m"] + w["w_b"] * row["body"]
            + w["w_vc"] * vli * row["ctx_neg"] + w["b"])


def fit(rows: list[dict[str, Any]], variant: str) -> Fitted:
    long_rows = [r for r in rows if is_long(r)]
    short_rows = [r for r in rows if not is_long(r)]
    return Fitted(
        long_w=fit_logistic(np.array([long_features(r, variant) for r in long_rows]),
                            np.array([r["neg"] for r in long_rows], dtype=float)),
        short_w=fit_logistic(np.array([short_features(r, variant) for r in short_rows]),
                             np.array([r["neg"] for r in short_rows], dtype=float)),
    )


def scorer(model: Fitted | None, variant: str, rules: dict[str, Any]) -> Callable[[dict[str, Any]], float]:
    def score(row: dict[str, Any]) -> float:
        if row["p_nonneg_text"] < rules["mismatch_p_nonneg_min"]:
            return math.nan
        if model is None:
            x = start_logit(row, rules)
        elif is_long(row):
            x = logit_of(model.long_w, long_features(row, variant))
        else:
            x = logit_of(model.short_w, short_features(row, variant))
        return cap(1 / (1 + math.exp(-x)), row, rules)
    return score


def auc(scores: np.ndarray, labels: np.ndarray) -> float:
    _, inverse, counts = np.unique(scores, return_inverse=True, return_counts=True)
    upper = np.cumsum(counts)
    ranks = (upper - (counts - 1) / 2)[inverse]  # 동점은 평균 순위
    pos = labels == 1
    n_pos, n_neg = pos.sum(), (~pos).sum()
    if n_pos == 0 or n_neg == 0:
        return math.nan
    return float((ranks[pos].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg))


def metrics(m: np.ndarray, y: np.ndarray, tau: float) -> dict[str, float]:
    filled = np.nan_to_num(m, nan=0.0)
    ask = filled >= tau
    hits = int((ask & (y == 1)).sum())
    return {
        "n": int(len(y)), "base_rate": round(float(y.mean()), 4), "confirm_rate": round(float(ask.mean()), 4),
        "n_confirm": int(ask.sum()), "hit_rate": round(hits / ask.sum(), 4) if ask.sum() else math.nan,
        "recall": round(hits / max(int(y.sum()), 1), 4), "AUC": round(auc(filled, y), 4),
    }


def choose_tau(m: np.ndarray, y: np.ndarray) -> float:
    """설계 §4.4: 확인 ≤ 15% 안에서 적중률 ≥ 45%를 지키는 가장 낮은 문턱(가장 많이 묻는 쪽).
    그런 문턱이 없으면 확인 비율이 10%가 되는 문턱(목표 미달은 보고서에서 드러난다)."""
    filled = np.nan_to_num(m, nan=0.0)
    ranked = np.sort(filled)[::-1]
    fallback_k = max(int(round(FALLBACK_CONFIRM * len(ranked))), 1)
    best: float | None = None
    for k in range(MIN_CONFIRMS, int(MAX_CONFIRM * len(ranked)) + 1):
        tau = float(ranked[k - 1])
        ask = filled >= tau
        if ask.mean() <= MAX_CONFIRM and float((y[ask] == 1).mean()) >= TARGET_HIT:
            best = tau
    return best if best is not None else float(ranked[fallback_k - 1])


def bootstrap_diff(rows: list[dict[str, Any]], m_a: np.ndarray, m_b: np.ndarray, tau_a: float, tau_b: float,
                   n_boot: int = 1000, seed: int = 134) -> dict[str, list[float]]:
    """화자 단위 부트스트랩: (A − B) 적중률·AUC 차이의 95% CI."""
    y = np.array([r["neg"] for r in rows])
    speakers = np.array([r["speaker_id"] for r in rows])
    uniq = np.unique(speakers)
    index = {s: np.flatnonzero(speakers == s) for s in uniq}
    rng = np.random.default_rng(seed)
    hit_d, auc_d = [], []
    for _ in range(n_boot):
        take = np.concatenate([index[s] for s in rng.choice(uniq, len(uniq))])
        ma, mb = metrics(m_a[take], y[take], tau_a), metrics(m_b[take], y[take], tau_b)
        if not (math.isnan(ma["hit_rate"]) or math.isnan(mb["hit_rate"])):
            hit_d.append(ma["hit_rate"] - mb["hit_rate"])
        auc_d.append(ma["AUC"] - mb["AUC"])
    def ci(values: list[float]) -> list[float]:
        return [round(float(np.quantile(values, 0.025)), 4), round(float(np.quantile(values, 0.975)), 4)]
    return {"hit_rate_diff_CI95": ci(hit_d), "AUC_diff_CI95": ci(auc_d)}


def subsets(rows: list[dict[str, Any]]) -> dict[str, np.ndarray]:
    return {
        "all": np.ones(len(rows), dtype=bool),
        "adult": np.array([r["dataset"] == "adult" for r in rows]),
        "teen": np.array([r["dataset"] == "teen" for r in rows]),
        "cue_괜찮": np.array([r["cue"] == "괜찮" for r in rows]),
        "short_turn": np.array([not is_long(r) for r in rows]),
    }


def main() -> None:
    rules = yaml.safe_load(RULES.read_text(encoding="utf-8"))
    fit_rows, test_rows = read_table("fit"), read_table("test")
    has_l = all("hidden_neg" in r for r in fit_rows + test_rows)
    variants = [v for v in VARIANTS if has_l or not v.endswith("_L")]
    fitted = {v: fit(fit_rows, v) for v in variants}
    models: dict[str, Callable[[dict[str, Any]], float]] = {"start": scorer(None, "vli", rules)}
    models |= {v: scorer(fitted[v], v, rules) for v in variants}
    y_fit = np.array([r["neg"] for r in fit_rows])
    y_test = np.array([r["neg"] for r in test_rows])
    adult_fit = subsets(fit_rows)["adult"]
    report: dict[str, Any] = {"n_fit": len(fit_rows), "n_test": len(test_rows), "models": {}, "weights": {
        v: {"long": np.round(f.long_w, 4).tolist(), "short": np.round(f.short_w, 4).tolist()} for v, f in fitted.items()
    }, "feature_order": {"long_cues": [*LONG_CUES, "p_ser", "ctx_neg", "body", "(hidden_neg)", "b"],
                         "short_cues": [*SHORT_CUES, "ctx_neg", "body", "(hidden_neg)", "b"]}}
    scores_test: dict[str, np.ndarray] = {}
    taus: dict[str, float] = {}
    for name, score in models.items():
        m_fit = np.array([score(r) for r in fit_rows])
        m_test = np.array([score(r) for r in test_rows])
        tau = choose_tau(m_fit[adult_fit], y_fit[adult_fit])
        taus[name], scores_test[name] = tau, m_test
        entry: dict[str, Any] = {"tau": round(tau, 4), "fit_adult": metrics(m_fit[adult_fit], y_fit[adult_fit], tau)}
        for subset, mask in subsets(test_rows).items():
            entry[f"test_{subset}"] = metrics(m_test[mask], y_test[mask], tau)
        report["models"][name] = entry
    pairs = [("vli", "no_voice"), ("cues", "no_voice")] + ([("cues_L", "no_voice_L")] if has_l else [])
    report["voice_contribution_test"] = {
        f"{a}-{b}": bootstrap_diff(test_rows, scores_test[a], scores_test[b], taus[a], taus[b]) for a, b in pairs
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
