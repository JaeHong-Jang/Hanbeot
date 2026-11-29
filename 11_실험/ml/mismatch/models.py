"""M9 표에 모델 점수를 붙인다: 텍스트 P_nonneg·ctx_neg(M6 대용, 로컬 klue), SER 보정 부정 확률 p_ser.

- ctx_neg = 같은 화자 직전 10구간 안 텍스트 P_neg 최댓값(설계 §4.3 "초기에는 M6 텍스트 극성의 최근 최댓값")
- body = 신체 호소어(rules.yaml)가 이번 턴 또는 직전 맥락에 있음
- p_ser = 미세조정 SER의 부정 확률을 calib_a에서 맞춘 온도로 보정. 1.5초 미만 턴은 None(짧은 턴 경로)
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any

import numpy as np
import torch
import yaml

from mismatch.build import OUT, REPO, RULES, V2
from ser.embed import read_rows
from ser.probe import LABELS

TEXT_MODEL = REPO / "11_실험" / "runs" / "probe" / "text_klue" / "model"
FINETUNE = REPO / "11_실험" / "runs" / "finetune"
SHORT_SEC = 1.5


def read_table(split: str) -> list[dict[str, Any]]:
    with gzip.open(OUT / f"{split}.jsonl.gz", "rt", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle]


def write_table(split: str, rows: list[dict[str, Any]]) -> None:
    with gzip.open(OUT / f"{split}.jsonl.gz", "wt", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def manifest_rows(ids: set[str]) -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    with gzip.open(V2 / "manifest.jsonl.gz", "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            if row["id"] in ids:
                found[row["id"]] = row
    return found


def text_p_neg(texts: dict[str, str]) -> dict[str, float]:
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    from ser.text_baseline import MAX_TOKENS

    tokenizer = AutoTokenizer.from_pretrained(TEXT_MODEL)
    model = AutoModelForSequenceClassification.from_pretrained(TEXT_MODEL).cuda().eval()
    keys = list(texts)
    out: dict[str, float] = {}
    neg = LABELS.index("neg")
    with torch.inference_mode():
        for start in range(0, len(keys), 512):
            part = keys[start:start + 512]
            enc = tokenizer([texts[k] or "" for k in part], truncation=True, max_length=MAX_TOKENS, padding=True,
                            return_tensors="pt").to("cuda")
            probs = torch.softmax(model(**enc).logits.float(), -1)[:, neg].cpu().numpy()
            out.update(zip(part, probs.tolist(), strict=True))
    return out


def fit_temperature(probs: np.ndarray, labels: np.ndarray) -> float:
    """calib_a 확률로 온도 T를 맞춘다(NLL 최소, 0.5~5 격자)."""
    logp = np.log(np.clip(probs, 1e-8, 1.0))
    best_t, best_nll = 1.0, np.inf
    for temp in np.arange(0.5, 5.01, 0.05):
        scaled = logp / temp
        scaled -= scaled.max(1, keepdims=True)
        log_norm = scaled - np.log(np.exp(scaled).sum(1, keepdims=True))
        nll = -log_norm[np.arange(len(labels)), labels].mean()
        if nll < best_nll:
            best_t, best_nll = float(temp), float(nll)
    return best_t


def ser_p_neg(rows: list[dict[str, Any]], name: str) -> tuple[dict[str, float], float]:
    from peft import PeftModel

    from ser.finetune import SerHead, load_encoder, predict

    run = FINETUNE / name
    calib_rows = read_rows("calib_a")
    temp = fit_temperature(np.load(run / "calib_a_probs.npy"),
                           np.array([LABELS.index(r["label"]) for r in calib_rows]))
    extractor, base = load_encoder(rank=32)
    encoder = PeftModel.from_pretrained(base.get_base_model(), run / "adapter").cuda()
    head = SerHead(encoder.config.encoder_layers + 1, encoder.config.d_model).cuda()
    head.load_state_dict(torch.load(run / "head.pt"))
    probs = predict(encoder, head, extractor, rows, torch.device("cuda"))
    logp = np.log(np.clip(probs, 1e-8, 1.0)) / temp
    calibrated = np.exp(logp - logp.max(1, keepdims=True))
    calibrated /= calibrated.sum(1, keepdims=True)
    neg = LABELS.index("neg")
    return {row["id"]: float(p) for row, p in zip(rows, calibrated[:, neg], strict=True)}, temp


def add_model_scores(ser_name: str | None) -> None:
    """ser_name이 None이면 텍스트 점수만 붙이고 p_ser는 None(예비 분석용)."""
    rules = yaml.safe_load(RULES.read_text(encoding="utf-8"))
    body_words = rules["mismatch_body_complaint_words"]
    tables = {split: read_table(split) for split in ("fit", "test")}
    ids = {r["id"] for rows in tables.values() for r in rows}
    ids |= {cid for rows in tables.values() for r in rows for cid in r["context_ids"]}
    manifest = manifest_rows(ids)
    p_neg = text_p_neg({k: v["text"] for k, v in manifest.items()})
    long_rows = [manifest[r["id"]] for rows in tables.values() for r in rows if r["duration"] >= SHORT_SEC]
    p_ser, temp = ser_p_neg(long_rows, ser_name) if ser_name else ({}, 1.0)
    for split, rows in tables.items():
        for row in rows:
            context = [p_neg[c] for c in row["context_ids"]]
            texts = [row["text"] or ""] + [manifest[c]["text"] or "" for c in row["context_ids"]]
            joined = [t.replace(" ", "") for t in texts]
            row["p_nonneg_text"] = round(1 - p_neg[row["id"]], 4)
            row["ctx_neg"] = round(max(context), 4) if context else 0.0
            row["body"] = int(any(w in t for w in body_words for t in joined))
            row["p_ser"] = round(p_ser[row["id"]], 4) if row["id"] in p_ser else None
            row["ser_temperature"] = round(temp, 3)
        write_table(split, rows)
        print(f"{split}: scored {len(rows)} (SER on {sum(r['p_ser'] is not None for r in rows)})", flush=True)


def main() -> None:
    raise SystemExit("python -m mismatch.build --stage models 로 실행")


if __name__ == "__main__":
    main()


__all__ = ["add_model_scores", "Path"]
