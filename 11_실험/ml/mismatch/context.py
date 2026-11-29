"""M8 맥락 모델 v0: 대상 턴 직전 10구간(양쪽 화자)의 감정 흐름 → 숨은 부정 확률 L (설계 §3 M8, §4.3).

- 구간 특징(8): 텍스트 3극성 확률, SER 3극성 확률(1.5초 이상, 아니면 0 + 가림 표시), 같은 화자 여부, log 길이
- 이번 턴은 보지 않는다(이번 턴 목소리는 M9의 VLI·p_ser로만 들어가 이중 계산 없음, 설계 v1.2)
- 모델: 1층 GRU(은닉 16) → 로지스틱. 두 가지: full(글+목소리), text(글만 = 목소리 기여 비교군)
- fit 행의 L은 화자 단위 5겹 교차 예측(out-of-fold)이라 M9 학습에 새지 않는다. test는 fit 전체로 학습한 모델로.

단계:
  features : 문맥 구간 텍스트·SER 확률 계산 → OUT/context_feats.npz (GPU, 원본 wav 읽기)
  train    : GRU 학습 → fit/test 표에 hidden_neg(full), hidden_neg_text 추가
  export   : fit 전체로 학습한 full GRU 무게 → runs/mismatch/context_gru.json (API `domain/context_model.py`가 읽음)
             + 검증용 고정값 → API tests/fixtures/context_gru_cases.json. 134로 학습한 무게는 git에 넣지 않으므로
               (NIA 질의 ③ 가중치 공개 대기) 고정값은 무작위 초기화 GRU + 합성 입력으로 만든다
사용: python -m mismatch.context --stage features|train|export
"""

from __future__ import annotations

import argparse
import json
import math

import numpy as np
import torch
from torch import nn

from mismatch.build import OUT
from mismatch.models import SHORT_SEC, manifest_rows, read_table, write_table
from ser.probe import LABELS

WINDOW = 10
FEATS = 8
TEXT_ONLY = [0, 1, 2, 6, 7]  # 텍스트 3 + 같은 화자 + log 길이


def context_ids(row: dict) -> list[str]:
    """manifest id = <conv>_s<seg_index:04d> → 직전 WINDOW개 id (오래된 것부터)."""
    conv, index = row["id"].rsplit("_s", 1)
    start = max(int(index) - WINDOW, 0)
    return [f"{conv}_s{i:04d}" for i in range(start, int(index))]


def text_probs(texts: dict[str, str]) -> dict[str, list[float]]:
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    from mismatch.models import TEXT_MODEL
    from ser.text_baseline import MAX_TOKENS

    tokenizer = AutoTokenizer.from_pretrained(TEXT_MODEL)
    model = AutoModelForSequenceClassification.from_pretrained(TEXT_MODEL).cuda().eval()
    keys, out = list(texts), {}
    with torch.inference_mode():
        for start in range(0, len(keys), 512):
            part = keys[start:start + 512]
            enc = tokenizer([texts[k] or "" for k in part], truncation=True, max_length=MAX_TOKENS, padding=True,
                            return_tensors="pt").to("cuda")
            probs = torch.softmax(model(**enc).logits.float(), -1).cpu().numpy()
            out.update(zip(part, probs.round(4).tolist(), strict=True))
    return out


def ser_probs(rows: list[dict], name: str) -> dict[str, list[float]]:
    from peft import PeftModel

    from mismatch.models import FINETUNE, fit_temperature
    from ser.embed import read_rows
    from ser.finetune import SerHead, load_encoder, predict

    run = FINETUNE / name
    calib = read_rows("calib_a")
    temp = fit_temperature(np.load(run / "calib_a_probs.npy"), np.array([LABELS.index(r["label"]) for r in calib]))
    extractor, base = load_encoder(rank=32)
    encoder = PeftModel.from_pretrained(base.get_base_model(), run / "adapter").cuda()
    head = SerHead(encoder.config.encoder_layers + 1, encoder.config.d_model).cuda()
    head.load_state_dict(torch.load(run / "head.pt"))
    ordered = sorted(rows, key=lambda r: (r["audio_path"], r["start"]))  # 느린 디스크: 파일 순서로 읽기
    probs = predict(encoder, head, extractor, ordered, torch.device("cuda"), workers=8)
    logp = np.log(np.clip(probs, 1e-8, 1.0)) / temp
    cal = np.exp(logp - logp.max(1, keepdims=True))
    cal /= cal.sum(1, keepdims=True)
    return {r["id"]: p for r, p in zip(ordered, cal.round(4).tolist(), strict=True)}


def build_features(ser_name: str) -> None:
    tables = {split: read_table(split) for split in ("fit", "test")}
    ids = {cid for rows in tables.values() for r in rows for cid in context_ids(r)}
    manifest = manifest_rows(ids)
    print(f"context segments {len(manifest)}", flush=True)
    text = text_probs({k: v["text"] for k, v in manifest.items()})
    ser = ser_probs([v for v in manifest.values() if v["duration"] >= SHORT_SEC], ser_name)
    keys = sorted(manifest)
    np.savez_compressed(
        OUT / "context_feats.npz", ids=np.array(keys),
        text=np.array([text[k] for k in keys], dtype=np.float32),
        ser=np.array([ser.get(k, [0.0, 0.0, 0.0]) for k in keys], dtype=np.float32),
        has_ser=np.array([k in ser for k in keys], dtype=np.float32),
        speaker=np.array([manifest[k]["speaker_id"] for k in keys]),
        duration=np.array([manifest[k]["duration"] for k in keys], dtype=np.float32),
    )
    print(f"saved {len(keys)} (SER on {len(ser)})", flush=True)


def sequences(rows: list[dict], feats: dict[str, np.ndarray]) -> tuple[torch.Tensor, torch.Tensor]:
    """(N, WINDOW, FEATS) 앞쪽 0 패딩 + 길이."""
    lookup = {k: i for i, k in enumerate(feats["ids"])}
    x = np.zeros((len(rows), WINDOW, FEATS), dtype=np.float32)
    lengths = np.zeros(len(rows), dtype=np.int64)
    for n, row in enumerate(rows):
        steps = [lookup[c] for c in context_ids(row) if c in lookup]
        lengths[n] = len(steps)
        for t, i in enumerate(steps, start=WINDOW - len(steps)):
            x[n, t, :3] = feats["text"][i]
            x[n, t, 3:6] = feats["ser"][i]
            x[n, t, 6] = float(feats["speaker"][i] == row["speaker_id"])
            x[n, t, 7] = math.log1p(float(feats["duration"][i]))
    return torch.from_numpy(x), torch.from_numpy(lengths)


class ContextGru(nn.Module):
    def __init__(self, inputs: int, hidden: int = 16) -> None:
        super().__init__()
        self.gru = nn.GRU(inputs, hidden, batch_first=True)
        self.out = nn.Linear(hidden, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        _, last = self.gru(x)
        return self.out(last[-1]).squeeze(-1)


def train_gru(x: torch.Tensor, y: torch.Tensor, epochs: int = 30, seed: int = 134) -> ContextGru:
    torch.manual_seed(seed)
    model = ContextGru(x.shape[-1])
    optim = torch.optim.AdamW(model.parameters(), lr=3e-3, weight_decay=1e-2)
    loss_fn = nn.BCEWithLogitsLoss()
    for _ in range(epochs):
        order = torch.randperm(len(y))
        for start in range(0, len(order), 256):
            idx = order[start:start + 256]
            loss = loss_fn(model(x[idx]), y[idx])
            optim.zero_grad()
            loss.backward()
            optim.step()
    return model.eval()


@torch.inference_mode()
def predict_l(model: ContextGru, x: torch.Tensor) -> np.ndarray:
    return torch.sigmoid(model(x)).numpy()


def out_of_fold(x: torch.Tensor, y: torch.Tensor, speakers: list[str], folds: int = 5) -> np.ndarray:
    """화자 단위 k겹: 자기 화자를 본 적 없는 모델로 예측."""
    uniq = sorted(set(speakers))
    rng = np.random.default_rng(134)
    fold_of = dict(zip(uniq, rng.integers(0, folds, len(uniq)), strict=True))
    which = np.array([fold_of[s] for s in speakers])
    pred = np.zeros(len(y), dtype=np.float32)
    for k in range(folds):
        train_mask = torch.from_numpy(which != k)
        model = train_gru(x[train_mask], y[train_mask])
        pred[which == k] = predict_l(model, x[torch.from_numpy(which == k)])
    return pred


def train_context() -> None:
    from mismatch.train import auc

    feats = dict(np.load(OUT / "context_feats.npz"))
    fit_rows, test_rows = read_table("fit"), read_table("test")
    x_fit, _ = sequences(fit_rows, feats)
    x_test, _ = sequences(test_rows, feats)
    y_fit = torch.tensor([r["neg"] for r in fit_rows], dtype=torch.float32)
    y_test = np.array([r["neg"] for r in test_rows])
    speakers = [r["speaker_id"] for r in fit_rows]
    report = {}
    for name, cols in (("hidden_neg", list(range(FEATS))), ("hidden_neg_text", TEXT_ONLY)):
        oof = out_of_fold(x_fit[..., cols], y_fit, speakers)
        test_l = predict_l(train_gru(x_fit[..., cols], y_fit), x_test[..., cols])
        for row, value in zip(fit_rows, oof, strict=True):
            row[name] = round(float(value), 4)
        for row, value in zip(test_rows, test_l, strict=True):
            row[name] = round(float(value), 4)
        report[name] = {"fit_oof_AUC": round(auc(oof, y_fit.numpy().astype(int)), 4),
                        "test_AUC": round(auc(test_l, y_test), 4)}
    write_table("fit", fit_rows)
    write_table("test", test_rows)
    print(json.dumps(report, ensure_ascii=False), flush=True)


def export_gru() -> None:
    """fit 전체로 full GRU를 학습해 무게를 JSON으로(runs, git 제외). 검증 고정값은 무작위 GRU로 따로 만든다."""
    from mismatch.build import REPO

    feats = dict(np.load(OUT / "context_feats.npz"))
    fit_rows = read_table("fit")
    x_fit, _ = sequences(fit_rows, feats)
    y_fit = torch.tensor([r["neg"] for r in fit_rows], dtype=torch.float32)
    model = train_gru(x_fit, y_fit)
    runs = REPO / "11_실험" / "runs" / "mismatch"
    runs.mkdir(parents=True, exist_ok=True)
    (runs / "context_gru.json").write_text(json.dumps(gru_spec(model)), encoding="utf-8")
    torch.manual_seed(7)
    probe = ContextGru(FEATS).eval()  # 무작위 초기화: 134 정보 없음
    rng = np.random.default_rng(7)
    cases = []
    for length in (0, 1, 4, 10, 10):
        x = np.zeros((1, WINDOW, FEATS), dtype=np.float32)
        steps = rng.dirichlet(np.ones(3), size=(length, 2)).reshape(length, 6) if length else np.zeros((0, 6))
        for t in range(length):
            x[0, WINDOW - length + t, :6] = steps[t]
            x[0, WINDOW - length + t, 6] = float(rng.integers(0, 2))
            x[0, WINDOW - length + t, 7] = math.log1p(float(rng.uniform(0.5, 10)))
        x = x.round(6)
        cases.append({"x": x[0, WINDOW - length:].tolist(), "L": float(predict_l(probe, torch.from_numpy(x))[0])})
    fixture = REPO / "10_구현" / "apps" / "api" / "tests" / "fixtures" / "context_gru_cases.json"
    fixture.parent.mkdir(parents=True, exist_ok=True)
    fixture.write_text(json.dumps({"model": gru_spec(probe), "cases": cases}), encoding="utf-8")
    print(f"exported GRU (hidden {model.gru.hidden_size}) + {len(cases)} random-model cases", flush=True)


def gru_spec(model: ContextGru) -> dict:
    """GRU 무게 + 입력 규약 → JSON 사전."""
    state = {k: v.detach().numpy().round(8).tolist() for k, v in model.state_dict().items()}
    return {
        "window": WINDOW, "hidden": model.gru.hidden_size, "inputs": FEATS,
        "features": ["text_neg", "text_neu", "text_pos", "ser_neg", "ser_neu", "ser_pos", "same_speaker",
                     "log1p_duration"],
        "padding": "front zeros to window; steps oldest→newest; SER zeros when turn < 1.5s",
        "gate_order": "r,z,n (torch.nn.GRU)",
        "weight_ih": state["gru.weight_ih_l0"], "weight_hh": state["gru.weight_hh_l0"],
        "bias_ih": state["gru.bias_ih_l0"], "bias_hh": state["gru.bias_hh_l0"],
        "out_weight": state["out.weight"][0], "out_bias": state["out.bias"][0],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=["features", "train", "export"], required=True)
    parser.add_argument("--ser", default="whisper_lora_r32")
    args = parser.parse_args()
    if args.stage == "features":
        build_features(args.ser)
    elif args.stage == "train":
        train_context()
    else:
        export_gru()


if __name__ == "__main__":
    main()
