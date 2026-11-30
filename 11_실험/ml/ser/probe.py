"""동결 임베딩 위 분류기 (마스터 플랜 S2: B2 선형 / B3 층 가중합 + MLP).

입력: ser.embed 캐시 (N, L, D) + 표본 manifest 라벨(3극성)
학습: train200, 조기 종료: dev UA, 보고: test UA·WA·macro-F1·부정 재현율 + 화자 부트스트랩 95% CI,
      성인/청소년 따로. 확률은 calib_a·test 모두 저장(S7 보정, M9 입력용).
출력: 11_실험/runs/probe/<backbone>_<head>/{report.json, calib_a_probs.npy, test_probs.npy}
사용: python -m ser.probe --backbone whisper --head mlp
"""

from __future__ import annotations

import argparse
import json
import time
from typing import Any, NamedTuple

import numpy as np
import torch
from torch import nn

from common.metrics import macro_f1, speaker_bootstrap_ua, ua, wa
from ser.embed import RUNS, read_rows

LABELS = ("neg", "neu", "pos")
OUT = RUNS.parent / "probe"


class Split(NamedTuple):
    x: torch.Tensor  # (N, L, D) fp16, CPU
    y: torch.Tensor  # (N,) int64
    rows: list[dict[str, Any]]


class LayerProbe(nn.Module):
    """층 가중합(softmax) → 선형 또는 2층 MLP."""

    def __init__(self, layers: int, dim: int, head: str, hidden: int = 256, dropout: float = 0.2,
                 n_classes: int = len(LABELS)) -> None:
        super().__init__()
        self.layer_logits = nn.Parameter(torch.zeros(layers))
        self.norm = nn.LayerNorm(dim)
        if head == "linear":
            self.head: nn.Module = nn.Linear(dim, n_classes)
        else:
            self.head = nn.Sequential(nn.Linear(dim, hidden), nn.GELU(), nn.Dropout(dropout),
                                      nn.Linear(hidden, n_classes))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        weights = torch.softmax(self.layer_logits, dim=0)
        pooled = torch.einsum("bld,l->bd", x, weights)
        return self.head(self.norm(pooled))


def load_split(backbone: str, sample: str) -> Split:
    rows = read_rows(sample)
    ids = json.loads((RUNS / backbone / f"{sample}.ids.json").read_text(encoding="utf-8"))
    if ids != [row["id"] for row in rows]:
        raise ValueError(f"{backbone}/{sample}: 임베딩 순서가 manifest와 다르다")
    x = torch.from_numpy(np.load(RUNS / backbone / f"{sample}.npy", mmap_mode="r")[:])
    y = torch.tensor([LABELS.index(row["label"]) for row in rows])
    return Split(x=x, y=y, rows=rows)


@torch.inference_mode()
def predict(model: nn.Module, x: torch.Tensor, device: torch.device, batch: int = 2048) -> np.ndarray:
    model.eval()
    probs = [torch.softmax(model(x[i:i + batch].to(device).float()), -1).cpu() for i in range(0, len(x), batch)]
    return torch.cat(probs).numpy()


def class_weights(y: torch.Tensor, n_classes: int = len(LABELS)) -> torch.Tensor:
    counts = torch.bincount(y, minlength=n_classes).float().clamp(min=1)
    return counts.sum() / (n_classes * counts)


def train(train_split: Split, dev: Split, head: str, device: torch.device, epochs: int = 12,
          batch: int = 512, lr: float = 1e-3, seed: int = 134, n_classes: int = len(LABELS),
          ) -> tuple[nn.Module, list[float]]:
    torch.manual_seed(seed)
    _, layers, dim = train_split.x.shape
    model = LayerProbe(layers, dim, head, n_classes=n_classes).to(device)
    optim = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-2)
    loss_fn = nn.CrossEntropyLoss(weight=class_weights(train_split.y, n_classes).to(device), label_smoothing=0.1)
    best_state, best_ua, history = None, -1.0, []
    dev_true = dev.y.numpy()
    for _ in range(epochs):
        model.train()
        order = torch.randperm(len(train_split.y))
        for start in range(0, len(order), batch):
            idx = order[start:start + batch]
            logits = model(train_split.x[idx].to(device).float())
            loss = loss_fn(logits, train_split.y[idx].to(device))
            optim.zero_grad()
            loss.backward()
            optim.step()
        score = ua(dev_true, predict(model, dev.x, device).argmax(1))
        history.append(round(score, 4))
        if score > best_ua:
            best_ua, best_state = score, {k: v.detach().clone() for k, v in model.state_dict().items()}
    if best_state is not None:
        model.load_state_dict(best_state)
    return model, history


def report_split(probs: np.ndarray, split: Split) -> dict[str, Any]:
    true, pred = split.y.numpy(), probs.argmax(1)
    speakers = np.array([row["speaker_id"] for row in split.rows])
    low, high = speaker_bootstrap_ua(true, pred, speakers)
    neg = LABELS.index("neg")
    result: dict[str, Any] = {
        "n": len(true), "UA": round(ua(true, pred), 4), "UA_CI95": [round(low, 4), round(high, 4)],
        "WA": round(wa(true, pred), 4), "macro_F1": round(macro_f1(true, pred), 4),
        "neg_recall": round(float(np.mean(pred[true == neg] == neg)), 4),
    }
    for dataset in ("adult", "teen"):
        mask = np.array([row["source"].endswith(dataset) for row in split.rows])
        if mask.any():
            result[f"UA_{dataset}"] = round(ua(true[mask], pred[mask]), 4)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backbone", required=True)
    parser.add_argument("--head", choices=["linear", "mlp"], default="mlp")
    parser.add_argument("--epochs", type=int, default=12)
    args = parser.parse_args()
    device = torch.device("cuda")
    started = time.time()
    train_split, dev = load_split(args.backbone, "train200"), load_split(args.backbone, "dev")
    model, history = train(train_split, dev, args.head, device, epochs=args.epochs)
    del train_split
    out = OUT / f"{args.backbone}_{args.head}"
    out.mkdir(parents=True, exist_ok=True)
    report: dict[str, Any] = {"backbone": args.backbone, "head": args.head, "dev_UA_by_epoch": history}
    layer_weights = torch.softmax(model.layer_logits.detach().cpu(), 0).numpy()  # type: ignore[union-attr]
    report["top_layers"] = [int(i) for i in np.argsort(layer_weights)[::-1][:5]]
    for sample in ("dev", "calib_a", "test"):
        split = dev if sample == "dev" else load_split(args.backbone, sample)
        probs = predict(model, split.x, device)
        np.save(out / f"{sample}_probs.npy", probs.astype(np.float32))
        report[sample] = report_split(probs, split)
    report["seconds"] = round(time.time() - started)
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
