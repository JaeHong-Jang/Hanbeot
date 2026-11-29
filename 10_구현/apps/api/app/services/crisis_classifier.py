"""독립 위기 분류기 어댑터(M15): 로컬 Qwen3.5-9B 4비트 제로샷, 위험 0~3 확률.

- Claude(응답 생성)와 따로 돈다. 생성하지 않고 답 첫 토큰 "0"~"3"의 확률만 읽는다.
- 프롬프트는 `03_에이전트/prompts/crisis_classifier_v0.txt` 하나를
  실험(11_실험/ml/crisis/llm_classifier.py)과 함께 쓴다.
- torch·transformers·bitsandbytes는 API 기본 의존성이 아니다. 없으면 `classify`가 None → 키워드·Claude 태그만으로 판정.
- 단계 변환은 domain(`crisis.classifier_level`), 문턱은 rules.yaml(`crisis_classifier_*`).
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from app.services.base import RiskProbs

LEVELS = ("0", "1", "2", "3")
LOGGER = logging.getLogger(__name__)


def build_prompt(instruction: str, context: Sequence[str], text: str) -> str:
    """실험 쪽 build_prompt와 같은 사용자 메시지(채팅 템플릿을 씌우기 전)."""
    history = "\n".join(f"- {turn}" for turn in context) if context else "(없음)"
    return f"{instruction}\n\n[앞선 사용자 말]\n{history}\n\n[이번 말]\n{text}\n\n위험 단계:"


class LocalCrisisClassifier:
    """처음 쓸 때 모델을 올린다. 실패하면 이후 계속 None."""

    def __init__(self, model_id: str, prompt_path: str) -> None:
        self.model_id = model_id
        self.prompt_path = Path(prompt_path)
        self._loaded: tuple[Any, Any] | None = None
        self._failed = False

    def _load(self) -> tuple[Any, Any] | None:
        if self._loaded is not None or self._failed:
            return self._loaded
        try:
            import torch
            from transformers import AutoModelForImageTextToText, AutoTokenizer, BitsAndBytesConfig

            quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                       bnb_4bit_compute_dtype=torch.bfloat16)
            tokenizer = AutoTokenizer.from_pretrained(self.model_id)
            model = AutoModelForImageTextToText.from_pretrained(self.model_id, quantization_config=quant,
                                                                device_map="cuda").eval()
            self._loaded = (tokenizer, model)
        except Exception:  # 의존성·GPU·모델 파일이 없으면 분류기 없이 동작
            LOGGER.warning("위기 분류기를 올리지 못했다. 키워드·태그만 쓴다.", exc_info=True)
            self._failed = True
        return self._loaded

    def classify(self, context: Sequence[str], text: str) -> RiskProbs | None:
        loaded = self._load()
        if loaded is None:
            return None
        import torch

        tokenizer, model = loaded
        instruction = self.prompt_path.read_text(encoding="utf-8").strip()
        messages = [{"role": "user", "content": build_prompt(instruction, context, text)}]
        prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True,
                                               enable_thinking=False)
        ids = [tokenizer.convert_tokens_to_ids(level) for level in LEVELS]
        with torch.inference_mode():
            logits = model(**tokenizer(prompt, return_tensors="pt").to("cuda")).logits[0, -1].float()
        none, distress, implicit, explicit = torch.softmax(logits[ids], -1).tolist()
        return RiskProbs(none=none, distress=distress, implicit=implicit, explicit=explicit)


def default_crisis_classifier() -> LocalCrisisClassifier:
    from app.config import get_settings

    settings = get_settings()
    return LocalCrisisClassifier(settings.crisis_model_id, settings.crisis_prompt_path)
