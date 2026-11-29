"""동결 백본의 층별 평균 임베딩 추출 (마스터 플랜 S2 B2·B3).

구간마다 모든 층의 hidden state를 유효 프레임에 대해 평균해 (층, 차원) fp16으로 저장한다.
층 가중합·분류기는 ser.probe가 이 캐시로 학습한다.

백본:
  whisper  : openai/whisper-large-v3 인코더. 위치 임베딩을 10초(500)로 잘라 30초 패딩을 없앤다
  wavlm    : microsoft/wavlm-large
  hubert_ko: team-lucid/hubert-base-korean
emotion2vec+는 funasr 의존·상업 이용 미확정(D6)이라 이 스크립트에서 뺀다.

출력: 11_실험/runs/emb/<backbone>/<sample>.npy (N, L, D) fp16 + <sample>.ids.json (git 제외, PC 밖 반출 금지)
사용: python -m ser.embed [--backbones whisper wavlm hubert_ko --samples dev calib_a train200 test]
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import time
from collections.abc import Sequence
from typing import Any, NamedTuple

import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset

from ser import cache
from ser.audio import REPO, SAMPLE_RATE, read_segment

SAMPLES = REPO / "09_데이터" / "processed" / "aihub134_v2" / "samples"
RUNS = REPO / "11_실험" / "runs" / "emb"
MAX_SEC = 10.0
MODEL_IDS = {
    "whisper": "openai/whisper-large-v3",
    "wavlm": "microsoft/wavlm-large",
    "hubert_ko": "team-lucid/hubert-base-korean",
}


class Batch(NamedTuple):
    ids: list[str]
    waves: list[np.ndarray]


class SegmentSet(Dataset[tuple[str, np.ndarray]]):
    """표본 구간. sample 캐시(ser.cache)가 있으면 거기서, 없으면 원본 wav에서 읽는다."""

    def __init__(self, rows: Sequence[dict[str, Any]], sample: str | None = None, preload: bool = False) -> None:
        self.rows = rows
        self.sample = sample if sample is not None and cache.exists(sample) else None
        self.audio: cache.CachedAudio | None = None
        if self.sample is not None and preload:  # 워커 fork 전에 RAM에 올려 공유
            self.audio = cache.CachedAudio(self.sample, in_memory=True)

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, index: int) -> tuple[str, np.ndarray]:
        row = self.rows[index]
        if self.sample is None:
            return row["id"], read_segment(row, max_sec=MAX_SEC)
        if self.audio is None:  # 워커 프로세스마다 따로 연다
            self.audio = cache.CachedAudio(self.sample)
        return row["id"], self.audio[index]


def collate(items: list[tuple[str, np.ndarray]]) -> Batch:
    return Batch(ids=[seg_id for seg_id, _ in items], waves=[wave for _, wave in items])


def read_rows(sample: str) -> list[dict[str, Any]]:
    with gzip.open(SAMPLES / f"{sample}.jsonl.gz", "rt", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle]


def masked_mean(hidden: torch.Tensor, valid: torch.Tensor) -> torch.Tensor:
    """hidden (L, B, T, D), valid (B,) 유효 프레임 수 → (B, L, D)."""
    steps = torch.arange(hidden.shape[2], device=hidden.device)
    mask = (steps[None, :] < valid[:, None]).to(hidden.dtype)  # (B, T)
    summed = torch.einsum("lbtd,bt->bld", hidden, mask)
    return summed / valid.clamp(min=1).to(hidden.dtype)[:, None, None]


class WhisperEncoder:
    """10초 입력용으로 위치 임베딩을 자른 Whisper 인코더."""

    def __init__(self, model_id: str, device: torch.device) -> None:
        from transformers import WhisperFeatureExtractor, WhisperModel

        self.extractor = WhisperFeatureExtractor.from_pretrained(model_id)
        encoder = WhisperModel.from_pretrained(model_id, torch_dtype=torch.bfloat16).encoder
        positions = int(MAX_SEC * 50)
        encoder.embed_positions.weight.data = encoder.embed_positions.weight.data[:positions].clone()
        encoder.embed_positions.num_embeddings = positions
        encoder.config.max_source_positions = positions
        self.encoder = encoder.to(device).eval()
        self.device = device

    @torch.inference_mode()
    def __call__(self, waves: list[np.ndarray]) -> torch.Tensor:
        n_samples = int(MAX_SEC * SAMPLE_RATE)
        feats = self.extractor(waves, sampling_rate=SAMPLE_RATE, return_tensors="pt", padding="max_length",
                               max_length=n_samples, device=str(self.device)).input_features
        out = self.encoder(feats.to(self.device, torch.bfloat16), output_hidden_states=True)
        hidden = torch.stack(out.hidden_states)  # (L, B, 500, D)
        valid = torch.tensor([math.ceil(len(w) / 320) for w in waves], device=self.device)
        return masked_mean(hidden.float(), valid)


class SslEncoder:
    """WavLM·HuBERT 계열: 파형 입력, 패딩 + 유효 길이로 평균."""

    def __init__(self, model_id: str, device: torch.device) -> None:
        from transformers import AutoFeatureExtractor, AutoModel

        self.extractor = AutoFeatureExtractor.from_pretrained(model_id)
        self.model = AutoModel.from_pretrained(model_id, torch_dtype=torch.bfloat16).to(device).eval()
        self.device = device

    @torch.inference_mode()
    def __call__(self, waves: list[np.ndarray]) -> torch.Tensor:
        inputs = self.extractor(waves, sampling_rate=SAMPLE_RATE, return_tensors="pt", padding=True,
                                return_attention_mask=True)
        values = inputs.input_values.to(self.device, torch.bfloat16)
        mask = inputs.attention_mask.to(self.device)
        out = self.model(values, attention_mask=mask, output_hidden_states=True)
        hidden = torch.stack(out.hidden_states)
        lengths = torch.tensor([len(w) for w in waves], device=self.device)
        valid = self.model._get_feat_extract_output_lengths(lengths)
        return masked_mean(hidden.float(), valid)


def make_encoder(backbone: str, device: torch.device) -> WhisperEncoder | SslEncoder:
    model_id = MODEL_IDS[backbone]
    return WhisperEncoder(model_id, device) if backbone == "whisper" else SslEncoder(model_id, device)


def extract(encoders: dict[str, WhisperEncoder | SslEncoder], sample: str, batch_size: int, workers: int) -> None:
    """한 표본을 한 번 읽어 여러 백본에 함께 넣는다(느린 디스크 대비). train200은 RAM에 올린다."""
    rows = read_rows(sample)
    loader = DataLoader(SegmentSet(rows, sample, preload=sample == "train200"), batch_size=batch_size,
                        num_workers=workers, collate_fn=collate)
    stores: dict[str, np.memmap] = {}
    ids: list[str] = []
    started = time.time()
    for batch in loader:
        for backbone, encoder in encoders.items():
            pooled = encoder(batch.waves).to(torch.float16).cpu().numpy()
            if backbone not in stores:
                (RUNS / backbone).mkdir(parents=True, exist_ok=True)
                stores[backbone] = np.lib.format.open_memmap(RUNS / backbone / f"{sample}.npy", mode="w+",
                                                             dtype=np.float16, shape=(len(rows), *pooled.shape[1:]))
            stores[backbone][len(ids):len(ids) + len(batch.ids)] = pooled
        ids.extend(batch.ids)
        if len(ids) % (batch_size * 200) < batch_size:
            print(f"[{sample}] {len(ids)}/{len(rows)} {len(ids) / (time.time() - started):.0f}/s", flush=True)
    for backbone, store in stores.items():
        store.flush()
        (RUNS / backbone / f"{sample}.ids.json").write_text(json.dumps(ids), encoding="utf-8")
    print(f"[{sample}] done {len(ids)} in {time.time() - started:.0f}s", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backbones", nargs="+", choices=sorted(MODEL_IDS), default=sorted(MODEL_IDS))
    parser.add_argument("--samples", nargs="+", default=["dev", "calib_a", "train200", "test"])
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    device = torch.device("cuda")
    encoders = {backbone: make_encoder(backbone, device) for backbone in args.backbones}
    for sample in args.samples:
        extract(encoders, sample, args.batch_size, args.workers)


if __name__ == "__main__":
    main()
