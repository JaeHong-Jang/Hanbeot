"""S3 미세조정: Whisper-large-v3 인코더 + LoRA r=32 + 층 가중합·어텐티브 풀링 분류기.

설정(마스터 플랜 S3, 설계값): 입력 ≤ 10초(위치 임베딩 500으로 잘라 30초 패딩 제거), LoRA는 어텐션 투영(q,k,v,out),
dropout 0.1, 손실 = 클래스 가중 CE + 라벨 스무딩 0.1, bf16 + 그래디언트 체크포인팅(16GB).
학습 train200, 조기 종료 dev UA, 보고 test(화자 부트스트랩 CI). 확률은 calib_a·test에 저장(보정·M9용).

출력: 11_실험/runs/finetune/<name>/{adapter/, head.pt, report.json, <sample>_probs.npy}
사용: python -m ser.finetune --name whisper_lora_r32 [--epochs 2 --batch 16 --accum 2]
"""

from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path
from typing import Any

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader

from ser.audio import SAMPLE_RATE
from ser.embed import MAX_SEC, MODEL_IDS, Batch, SegmentSet, collate, read_rows
from ser.probe import LABELS, Split, class_weights, report_split
from ser.protocols import SEVEN

OUT = Path(__file__).resolve().parents[2] / "runs" / "finetune"
POSITIONS = int(MAX_SEC * 50)


class AttentivePool(nn.Module):
    def __init__(self, dim: int) -> None:
        super().__init__()
        self.score = nn.Linear(dim, 1)

    def forward(self, hidden: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
        logits = self.score(hidden).squeeze(-1).masked_fill(~mask, -1e4)
        weights = torch.softmax(logits, dim=-1)
        return torch.einsum("bt,btd->bd", weights, hidden)


class SerHead(nn.Module):
    """층 가중합 → 어텐티브 풀링 → 2층 MLP."""

    def __init__(self, layers: int, dim: int, hidden: int = 256, dropout: float = 0.2, aux_classes: int = 0) -> None:
        super().__init__()
        self.layer_logits = nn.Parameter(torch.zeros(layers))
        self.norm = nn.LayerNorm(dim)
        self.pool = AttentivePool(dim)
        self.mlp = nn.Sequential(nn.Linear(dim, hidden), nn.GELU(), nn.Dropout(dropout), nn.Linear(hidden, len(LABELS)))
        self.aux = nn.Linear(dim, aux_classes) if aux_classes else None  # 보조 과제(7감정). 저장 때 뺀다

    def pooled(self, hidden_states: tuple[torch.Tensor, ...], mask: torch.Tensor) -> torch.Tensor:
        weights = torch.softmax(self.layer_logits, dim=0)
        mixed = sum(w * h for w, h in zip(weights, hidden_states, strict=True))
        return self.pool(self.norm(mixed.float()), mask)

    def forward(self, hidden_states: tuple[torch.Tensor, ...], mask: torch.Tensor) -> torch.Tensor:
        return self.mlp(self.pooled(hidden_states, mask))

    def forward_both(self, hidden_states: tuple[torch.Tensor, ...], mask: torch.Tensor
                     ) -> tuple[torch.Tensor, torch.Tensor | None]:
        pooled = self.pooled(hidden_states, mask)
        return self.mlp(pooled), (self.aux(pooled) if self.aux is not None else None)

    def main_state(self) -> dict[str, torch.Tensor]:
        """앱(services/ser_lora.py)이 읽는 키만. 보조 머리는 뺀다."""
        return {k: v for k, v in self.state_dict().items() if not k.startswith("aux.")}


def load_encoder(rank: int) -> tuple[Any, Any]:
    from peft import LoraConfig, get_peft_model
    from transformers import WhisperFeatureExtractor, WhisperModel

    model_id = MODEL_IDS["whisper"]
    extractor = WhisperFeatureExtractor.from_pretrained(model_id)
    encoder = WhisperModel.from_pretrained(model_id, torch_dtype=torch.bfloat16).encoder
    encoder.embed_positions.weight.data = encoder.embed_positions.weight.data[:POSITIONS].clone()
    encoder.embed_positions.num_embeddings = POSITIONS
    encoder.config.max_source_positions = POSITIONS
    encoder.gradient_checkpointing_enable()
    config = LoraConfig(r=rank, lora_alpha=2 * rank, lora_dropout=0.1,
                        target_modules=["q_proj", "k_proj", "v_proj", "out_proj"])
    return extractor, get_peft_model(encoder, config)


def features(extractor: Any, batch: Batch, device: torch.device) -> tuple[torch.Tensor, torch.Tensor]:
    n_samples = int(MAX_SEC * SAMPLE_RATE)
    feats = extractor(batch.waves, sampling_rate=SAMPLE_RATE, return_tensors="pt", padding="max_length",
                      max_length=n_samples, device=str(device)).input_features.to(device, torch.bfloat16)
    valid = torch.tensor([math.ceil(len(w) / 320) for w in batch.waves], device=device)
    mask = torch.arange(POSITIONS, device=device)[None, :] < valid[:, None]
    return feats, mask


def forward(encoder: Any, head: SerHead, feats: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
    out = encoder(input_features=feats, output_hidden_states=True)
    return head(out.hidden_states, mask)


@torch.inference_mode()
def predict(encoder: Any, head: SerHead, extractor: Any, rows: list[dict[str, Any]], device: torch.device,
            batch: int = 32, workers: int = 8, sample: str | None = None) -> np.ndarray:
    encoder.eval()
    head.eval()
    loader = DataLoader(SegmentSet(rows, sample), batch_size=batch, num_workers=workers, collate_fn=collate)
    probs = []
    for part in loader:
        feats, mask = features(extractor, part, device)
        with torch.autocast("cuda", dtype=torch.bfloat16):
            logits = forward(encoder, head, feats, mask)
        probs.append(torch.softmax(logits.float(), -1).cpu())
    return torch.cat(probs).numpy()


def labels_of(rows: list[dict[str, Any]]) -> torch.Tensor:
    return torch.tensor([LABELS.index(row["label"]) for row in rows])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="whisper_lora_r32")
    parser.add_argument("--rank", type=int, default=32)
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--accum", type=int, default=2)
    parser.add_argument("--lr", type=float, default=1e-4)
    parser.add_argument("--head-lr", type=float, default=1e-3)
    parser.add_argument("--evals-per-epoch", type=int, default=4)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--train-sample", default="train200", help="train200 | train1000 …")
    parser.add_argument("--aux7-weight", type=float, default=0.0, help="7감정 보조 과제 손실 무게(0 = 끔)")
    parser.add_argument("--preload", choices=["auto", "yes", "no"], default="auto",
                        help="학습 음성 캐시를 RAM에 올림. auto = train200만(train1000은 약 110GB라 SSD에서 읽음)")
    args = parser.parse_args()
    torch.manual_seed(134)
    device = torch.device("cuda")
    started = time.time()
    out = OUT / args.name
    out.mkdir(parents=True, exist_ok=True)
    extractor, encoder = load_encoder(args.rank)
    encoder.to(device)
    head = SerHead(encoder.config.encoder_layers + 1, encoder.config.d_model,
                   aux_classes=len(SEVEN) if args.aux7_weight > 0 else 0).to(device)
    train_rows, dev_rows = read_rows(args.train_sample), read_rows("dev")
    preload = args.preload == "yes" or (args.preload == "auto" and args.train_sample == "train200")
    y_train = labels_of(train_rows)
    loss_fn = nn.CrossEntropyLoss(weight=class_weights(y_train).to(device), label_smoothing=0.1)
    optim = torch.optim.AdamW([
        {"params": [p for p in encoder.parameters() if p.requires_grad], "lr": args.lr},
        {"params": head.parameters(), "lr": args.head_lr},
    ], weight_decay=1e-2)
    loader = DataLoader(SegmentSet(train_rows, args.train_sample, preload=preload), batch_size=args.batch,
                        shuffle=True,
                        num_workers=args.workers,
                        collate_fn=collate, drop_last=True, persistent_workers=True)
    total_steps = args.epochs * len(loader) // args.accum
    sched = torch.optim.lr_scheduler.OneCycleLR(optim, max_lr=[args.lr, args.head_lr], total_steps=total_steps,
                                                pct_start=0.05)
    label_of = {row["id"]: LABELS.index(row["label"]) for row in train_rows}
    label7_of = {row["id"]: SEVEN.index(row["label7"]) for row in train_rows}
    aux_weights = class_weights(torch.tensor(list(label7_of.values())), len(SEVEN)).to(device)
    aux_loss_fn = nn.CrossEntropyLoss(weight=aux_weights, label_smoothing=0.1)
    eval_every = max(len(loader) // args.evals_per_epoch, 1)
    dev_split = Split(x=torch.empty(0), y=labels_of(dev_rows), rows=dev_rows)
    best_ua, history, step = -1.0, [], 0
    print(json.dumps({"loaded_minutes": round((time.time() - started) / 60, 1)}), flush=True)
    for epoch in range(args.epochs):
        epoch_started = time.time()
        for index, part in enumerate(loader, start=1):
            encoder.train()
            head.train()
            feats, mask = features(extractor, part, device)
            target = torch.tensor([label_of[seg_id] for seg_id in part.ids], device=device)
            with torch.autocast("cuda", dtype=torch.bfloat16):
                main_logits, aux_logits = head.forward_both(
                    encoder(input_features=feats, output_hidden_states=True).hidden_states, mask)
            loss = loss_fn(main_logits.float(), target)
            if aux_logits is not None:
                target7 = torch.tensor([label7_of[seg_id] for seg_id in part.ids], device=device)
                loss = loss + args.aux7_weight * aux_loss_fn(aux_logits.float(), target7)
            loss = loss / args.accum
            loss.backward()
            if index % args.accum == 0:
                torch.nn.utils.clip_grad_norm_(list(encoder.parameters()) + list(head.parameters()), 1.0)
                optim.step()
                sched.step()
                optim.zero_grad()
                step += 1
            if index % 200 == 0:
                rate = index * args.batch / (time.time() - epoch_started)
                print(json.dumps({"epoch": epoch, "batch": index, "of": len(loader), "seg_per_s": round(rate, 1),
                                  "loss": round(float(loss) * args.accum, 4)}), flush=True)
            if index % eval_every == 0:
                dev_probs = predict(encoder, head, extractor, dev_rows, device, sample="dev")
                score = report_split(dev_probs, dev_split)["UA"]
                history.append({"epoch": epoch, "batch": index, "dev_UA": score,
                                "minutes": round((time.time() - started) / 60, 1)})
                print(json.dumps(history[-1]), flush=True)
                if score > best_ua:
                    best_ua = score
                    encoder.save_pretrained(out / "adapter")
                    torch.save(head.main_state(), out / "head.pt")
    from peft import PeftModel

    _, base = load_encoder(args.rank)
    encoder = PeftModel.from_pretrained(base.get_base_model(), out / "adapter").to(device)
    head.load_state_dict(torch.load(out / "head.pt"), strict=False)  # 보조 머리는 저장하지 않았다
    report: dict[str, Any] = {"name": args.name, "args": vars(args), "history": history}
    for sample in ("dev", "calib_a", "test"):
        rows = dev_rows if sample == "dev" else read_rows(sample)
        probs = predict(encoder, head, extractor, rows, device, sample=sample)
        np.save(out / f"{sample}_probs.npy", probs.astype(np.float32))
        report[sample] = report_split(probs, Split(x=torch.empty(0), y=labels_of(rows), rows=rows))
    report["minutes"] = round((time.time() - started) / 60, 1)
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
