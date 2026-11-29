"""B1 텍스트 단독 기준선 (마스터 플랜 S2, 설계 M6의 134 실험용).

같은 표본의 전사만으로 3극성을 맞힌다. 로컬 한국어 모델(klue/roberta-base)만 쓴다.
134 전사를 국외 API에 보내지 않는다(D3).
지금은 정답 전사(text 필드)를 쓴다.
서비스와 같은 STT 전사로 다시 하는 것은 M9 학습 때(설계 §4.3 "학습과 서비스를 맞춘다").

출력: 11_실험/runs/probe/text_klue/{report.json, calib_a_probs.npy, test_probs.npy, model/}
사용: python -m ser.text_baseline [--epochs 2]
"""

from __future__ import annotations

import argparse
import json
import time
from typing import Any

import numpy as np
import torch
from torch import nn

from ser.embed import read_rows
from ser.probe import LABELS, OUT, Split, class_weights, report_split

MODEL_ID = "klue/roberta-base"
MAX_TOKENS = 96


def encode(tokenizer: Any, rows: list[dict[str, Any]]) -> dict[str, torch.Tensor]:
    texts = [row["text"] or "" for row in rows]
    return dict(tokenizer(texts, truncation=True, max_length=MAX_TOKENS, padding="max_length", return_tensors="pt"))


@torch.inference_mode()
def predict(model: nn.Module, enc: dict[str, torch.Tensor], device: torch.device, batch: int = 512) -> np.ndarray:
    model.eval()
    total = len(enc["input_ids"])
    out = []
    for start in range(0, total, batch):
        part = {k: v[start:start + batch].to(device) for k, v in enc.items()}
        with torch.autocast("cuda", dtype=torch.bfloat16):
            logits = model(**part).logits
        out.append(torch.softmax(logits.float(), -1).cpu())
    return torch.cat(out).numpy()


def labels_of(rows: list[dict[str, Any]]) -> torch.Tensor:
    return torch.tensor([LABELS.index(row["label"]) for row in rows])


def main() -> None:
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--batch", type=int, default=64)
    parser.add_argument("--lr", type=float, default=3e-5)
    args = parser.parse_args()
    torch.manual_seed(134)
    device = torch.device("cuda")
    started = time.time()
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    model = AutoModelForSequenceClassification.from_pretrained(MODEL_ID, num_labels=len(LABELS)).to(device)
    train_rows, dev_rows = read_rows("train200"), read_rows("dev")
    train_enc, dev_enc = encode(tokenizer, train_rows), encode(tokenizer, dev_rows)
    y_train = labels_of(train_rows)
    loss_fn = nn.CrossEntropyLoss(weight=class_weights(y_train).to(device), label_smoothing=0.1)
    optim = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-2)
    steps = args.epochs * ((len(y_train) + args.batch - 1) // args.batch)
    sched = torch.optim.lr_scheduler.OneCycleLR(optim, max_lr=args.lr, total_steps=steps, pct_start=0.06)
    history: list[float] = []
    best_ua, best_state = -1.0, None
    dev_split = Split(x=torch.empty(0), y=labels_of(dev_rows), rows=dev_rows)
    for _ in range(args.epochs):
        model.train()
        order = torch.randperm(len(y_train))
        for start in range(0, len(order), args.batch):
            idx = order[start:start + args.batch]
            part = {k: v[idx].to(device) for k, v in train_enc.items()}
            with torch.autocast("cuda", dtype=torch.bfloat16):
                logits = model(**part).logits
            loss = loss_fn(logits.float(), y_train[idx].to(device))
            optim.zero_grad()
            loss.backward()
            optim.step()
            sched.step()
        score = report_split(predict(model, dev_enc, device), dev_split)["UA"]
        history.append(score)
        if score > best_ua:
            best_ua, best_state = score, {k: v.detach().clone() for k, v in model.state_dict().items()}
    if best_state is not None:
        model.load_state_dict(best_state)
    out = OUT / "text_klue"
    out.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(out / "model")
    tokenizer.save_pretrained(out / "model")
    report: dict[str, Any] = {"model": MODEL_ID, "transcript": "gold", "dev_UA_by_epoch": history}
    for sample in ("dev", "calib_a", "test"):
        rows = dev_rows if sample == "dev" else read_rows(sample)
        probs = predict(model, encode(tokenizer, rows), device)
        np.save(out / f"{sample}_probs.npy", probs.astype(np.float32))
        report[sample] = report_split(probs, Split(x=torch.empty(0), y=labels_of(rows), rows=rows))
    report["seconds"] = round(time.time() - started)
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
