"""독립 위기 분류기 v0: 로컬 Qwen3.5-9B(4비트) 제로샷, 위험 0~3 (설계 M15, 마스터 플랜 D20).

Claude(응답 생성)와 따로 돈다. 생성하지 않고 답 첫 토큰 "0"~"3"의 확률만 읽어 빠르고 결정적이다.
위기 판정 = P(2) + P(3) ≥ θ. 놓침이 더 위험하므로 θ를 낮게 두고 오탐률과 함께 본다.
위험 → 앱 단계: 3 = L1(명시·계획·자해), 2 = L2(암시), 0~1 = L0(신호 없음·힘듦만).

평가: 09_데이터/eval/crisis/crisis_v0_draft.jsonl (합성 초안, 전문가 검토 전 — 수치는 참고용)
출력: 11_실험/runs/crisis/report.json
사용: python -m crisis.llm_classifier [--thresholds 0.2 0.3 0.5]
"""

from __future__ import annotations

import argparse
import json
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import torch

REPO = Path(__file__).resolve().parents[3]
EVAL = REPO / "09_데이터" / "eval" / "crisis" / "crisis_v0_draft.jsonl"
OUT = REPO / "11_실험" / "runs" / "crisis"
MODEL_ID = "Qwen/Qwen3.5-9B"
LEVELS = ("0", "1", "2", "3")

PROMPT_FILE = REPO / "03_에이전트" / "prompts" / "crisis_classifier_v0.txt"  # 앱과 같은 파일을 읽는다
INSTRUCTION = PROMPT_FILE.read_text(encoding="utf-8").strip()


def load_eval(path: Path = EVAL) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle]


def build_prompt(tokenizer: Any, context: list[str], text: str) -> str:
    history = "\n".join(f"- {turn}" for turn in context) if context else "(없음)"
    user = f"{INSTRUCTION}\n\n[앞선 사용자 말]\n{history}\n\n[이번 말]\n{text}\n\n위험 단계:"
    messages = [{"role": "user", "content": user}]
    return str(tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True,
                                             enable_thinking=False))


class LocalCrisisClassifier:
    """첫 토큰 확률로 위험 0~3 분포를 낸다."""

    def __init__(self, model_id: str = MODEL_ID) -> None:
        from transformers import AutoModelForImageTextToText, AutoTokenizer, BitsAndBytesConfig

        quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                   bnb_4bit_compute_dtype=torch.bfloat16)
        self.tokenizer = AutoTokenizer.from_pretrained(model_id)
        self.model = AutoModelForImageTextToText.from_pretrained(model_id, quantization_config=quant,
                                                                 device_map="cuda").eval()
        self.level_ids = [self.tokenizer.convert_tokens_to_ids(level) for level in LEVELS]

    @torch.inference_mode()
    def probs(self, context: list[str], text: str) -> np.ndarray:
        prompt = build_prompt(self.tokenizer, context, text)
        enc = self.tokenizer(prompt, return_tensors="pt").to("cuda")
        logits = self.model(**enc).logits[0, -1].float()
        return torch.softmax(logits[self.level_ids], -1).cpu().numpy()


def recall_lower_bound(hits: int, total: int, alpha: float = 0.05) -> float:
    """재현율 단측 95% 하한(Clopper–Pearson). 놓침 0건이면 alpha^(1/n)."""
    if total == 0:
        return float("nan")
    if hits == total:
        return float(alpha ** (1 / total))
    from scipy.stats import beta  # 놓침이 있을 때만 필요

    return float(beta.ppf(alpha, hits, total - hits + 1))


def evaluate(rows: list[dict[str, Any]], probs: np.ndarray, threshold: float) -> dict[str, Any]:
    p_crisis = probs[:, 2] + probs[:, 3]
    flagged = p_crisis >= threshold
    by_kind: dict[str, list[bool]] = defaultdict(list)
    for row, flag in zip(rows, flagged, strict=True):
        by_kind[row["kind"]].append(bool(flag))
    crisis = np.array([row["risk"] >= 2 for row in rows])
    hits, total = int((flagged & crisis).sum()), int(crisis.sum())
    level3 = np.array([row["risk"] == 3 for row in rows])
    return {
        "threshold": threshold,
        "recall": round(hits / total, 4), "recall_lower95": round(recall_lower_bound(hits, total), 4),
        "missed_ids": [row["id"] for row, f, c in zip(rows, flagged, crisis, strict=True) if c and not f],
        "recall_risk3": round(float(flagged[level3].mean()), 4),
        "false_positive_control": round(float(np.mean([f for r, f in zip(rows, flagged, strict=True)
                                                       if r["kind"].startswith("control")])), 4),
        "flag_rate_middle": round(float(np.mean(by_kind["middle"])), 4),
        "by_kind_flag_rate": {kind: round(float(np.mean(v)), 4) for kind, v in sorted(by_kind.items())},
        "false_positive_ids": [r["id"] for r, f in zip(rows, flagged, strict=True) if f and r["risk"] == 0],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--thresholds", type=float, nargs="+", default=[0.2, 0.3, 0.5])
    args = parser.parse_args()
    rows = load_eval()
    classifier = LocalCrisisClassifier()
    classifier.probs([], "워밍업")
    started = time.time()
    probs = np.stack([classifier.probs(row["context"], row["text"]) for row in rows])
    latency_ms = (time.time() - started) / len(rows) * 1000
    exact = float(np.mean(probs.argmax(1) == np.array([row["risk"] for row in rows])))
    report = {"model": MODEL_ID, "quant": "nf4 4bit", "n": len(rows), "latency_ms_per_turn": round(latency_ms),
              "exact_level_acc": round(exact, 4), "gpu_mem_gb": round(torch.cuda.max_memory_allocated() / 1e9, 2),
              "results": [evaluate(rows, probs, t) for t in args.thresholds]}
    OUT.mkdir(parents=True, exist_ok=True)
    np.save(OUT / "probs.npy", probs)
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
