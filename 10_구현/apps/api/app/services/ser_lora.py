"""SER 어댑터: Whisper-large-v3 인코더 + LoRA r=32 + 머리(11_실험 E001, test UA 0.554).

- 모델 파일(adapter/, head.pt, temperature.json)은 git 밖 `settings.ser_lora_dir`에 있다(134 학습 무게, NIA 질의 ③).
- torch·transformers·peft는 API 기본 의존성이 아니다. 없거나 파일이 없으면 `available()`이 False, `predict`는 None
  → 파이프라인은 SER 없는 무게 세트(no_ser·minimal)로 판정한다.
- 머리 구조는 11_실험/ml/ser/finetune.py의 SerHead와 같아야 한다(state_dict 키가 맞아야 로드된다).
- 입력: 16kHz mono 파형(최대 10초). 출력: 온도 보정한 3극성 확률.
"""

from __future__ import annotations

import json
import logging
import math
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from app.services.base import SerProbs

SAMPLE_RATE = 16000
MAX_SEC = 10.0
POSITIONS = int(MAX_SEC * 50)
MODEL_ID = "openai/whisper-large-v3"
LOGGER = logging.getLogger(__name__)


def build_head(torch: Any, layers: int, dim: int) -> Any:
    """ml SerHead와 같은 모듈: 층 가중합 → LayerNorm → 어텐티브 풀링 → MLP(256)."""
    nn = torch.nn

    class AttentivePool(nn.Module):  # type: ignore[misc, name-defined]
        def __init__(self) -> None:
            super().__init__()
            self.score = nn.Linear(dim, 1)

        def forward(self, hidden: Any, mask: Any) -> Any:
            logits = self.score(hidden).squeeze(-1).masked_fill(~mask, -1e4)
            return torch.einsum("bt,btd->bd", torch.softmax(logits, dim=-1), hidden)

    class SerHead(nn.Module):  # type: ignore[misc, name-defined]
        def __init__(self) -> None:
            super().__init__()
            self.layer_logits = nn.Parameter(torch.zeros(layers))
            self.norm = nn.LayerNorm(dim)
            self.pool = AttentivePool()
            self.mlp = nn.Sequential(nn.Linear(dim, 256), nn.GELU(), nn.Dropout(0.2), nn.Linear(256, 3))

        def forward(self, hidden_states: Any, mask: Any) -> Any:
            weights = torch.softmax(self.layer_logits, dim=0)
            mixed = sum(w * h for w, h in zip(weights, hidden_states, strict=True))
            return self.mlp(self.pool(self.norm(mixed.float()), mask))

    return SerHead()


class LoraSer:
    """지연 로드 SER 클라이언트. 첫 `predict`에서 모델을 올린다."""

    def __init__(self, model_dir: str, device: str = "cuda") -> None:
        self.model_dir = Path(model_dir)
        self.device = device
        self._loaded: dict[str, Any] | None = None
        self._failed = False

    def available(self) -> bool:
        if self._failed:
            return False
        has_files = (self.model_dir / "adapter").is_dir() and (self.model_dir / "head.pt").is_file()
        try:
            import peft  # noqa: F401
            import torch  # noqa: F401
            import transformers  # noqa: F401
        except ImportError:
            return False
        return has_files

    def _load(self) -> dict[str, Any]:
        import torch
        from peft import PeftModel
        from transformers import WhisperFeatureExtractor, WhisperModel

        encoder = WhisperModel.from_pretrained(MODEL_ID, torch_dtype=torch.bfloat16).encoder
        encoder.embed_positions.weight.data = encoder.embed_positions.weight.data[:POSITIONS].clone()
        encoder.embed_positions.num_embeddings = POSITIONS
        encoder.config.max_source_positions = POSITIONS
        encoder = PeftModel.from_pretrained(encoder, self.model_dir / "adapter").to(self.device).eval()
        head = build_head(torch, encoder.config.encoder_layers + 1, encoder.config.d_model)
        head.load_state_dict(torch.load(self.model_dir / "head.pt", map_location=self.device))
        temp_file = self.model_dir / "temperature.json"
        temperature = json.loads(temp_file.read_text())["temperature"] if temp_file.is_file() else 1.0
        return {"torch": torch, "extractor": WhisperFeatureExtractor.from_pretrained(MODEL_ID),
                "encoder": encoder, "head": head.to(self.device).eval(), "temperature": float(temperature)}

    def predict(self, wave: Sequence[float]) -> SerProbs | None:
        """파형 → 보정 확률. 쓸 수 없으면 None(파이프라인은 SER 없이 진행)."""
        if not self.available():
            return None
        try:
            if self._loaded is None:
                self._loaded = self._load()
            return self._infer(list(wave[: int(MAX_SEC * SAMPLE_RATE)]))
        except Exception:  # noqa: BLE001 — 모델 오류로 대화가 멈추면 안 된다
            LOGGER.exception("SER 추론 실패 → 이 세션은 SER 없이 진행")
            self._failed = True
            return None

    def _infer(self, wave: list[float]) -> SerProbs:
        assert self._loaded is not None
        torch = self._loaded["torch"]
        feats = self._loaded["extractor"]([wave], sampling_rate=SAMPLE_RATE, return_tensors="pt",
                                          padding="max_length", max_length=int(MAX_SEC * SAMPLE_RATE))
        valid = math.ceil(len(wave) / 320)
        mask = (torch.arange(POSITIONS) < valid)[None, :].to(self.device)
        with torch.inference_mode():
            out = self._loaded["encoder"](input_features=feats.input_features.to(self.device, torch.bfloat16),
                                          output_hidden_states=True)
            logits = self._loaded["head"](out.hidden_states, mask).float()[0]
            probs = torch.softmax(logits / self._loaded["temperature"], dim=-1).cpu().tolist()
        return SerProbs(neg=probs[0], neu=probs[1], pos=probs[2])


def default_ser_client() -> LoraSer:
    """설정(ser_lora_dir, ser_device)으로 만든 클라이언트."""
    from app.config import get_settings

    settings = get_settings()
    return LoraSer(settings.ser_lora_dir, settings.ser_device)
