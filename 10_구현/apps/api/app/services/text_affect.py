"""M6 텍스트 극성 어댑터: 로컬 klue/roberta-base 3극성 분류기(11_실험 B1, test UA 0.434).

- 무게는 git 밖 `settings.text_affect_dir`(134로 학습, NIA 질의 ③). torch·transformers가 없거나 무게가 없으면
  None → 불일치 판정을 하지 않는다(확인 질문 없음). 라벨 순서는 실험과 같은 (neg, neu, pos).
- **학습·서비스 차이**: 134 **정답 전사**로 학습했는데 서비스에서는 **RTZR 전사**가 들어온다(설계 §4.3 "학습과
  서비스를 맞춘다" 미충족). 띄어쓰기·간투사·오인식이 다르므로 서비스 전사로 다시 학습하기 전까지 점수가 낮을 수 있다.
- 사용자 발화 원문은 로그에 남기지 않는다(CLAUDE.md 규약 6).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from app.services.base import TextProbs

MAX_TOKENS = 96  # 실험(ser.text_baseline.MAX_TOKENS)과 같게
LOGGER = logging.getLogger(__name__)


class KlueTextAffect:
    """처음 쓸 때 모델을 올린다. 실패하면 이후 계속 None."""

    def __init__(self, model_dir: str, device: str = "cpu") -> None:
        self.model_dir = Path(model_dir)
        self.device = device
        self._loaded: tuple[Any, Any] | None = None
        self._failed = False

    def available(self) -> bool:
        return self._load() is not None

    def _load(self) -> tuple[Any, Any] | None:
        if self._loaded is not None or self._failed:
            return self._loaded
        try:
            if not self.model_dir.exists():
                raise FileNotFoundError(self.model_dir)
            from transformers import AutoModelForSequenceClassification, AutoTokenizer

            tokenizer = AutoTokenizer.from_pretrained(self.model_dir)
            model = AutoModelForSequenceClassification.from_pretrained(self.model_dir).to(self.device).eval()
            self._loaded = (tokenizer, model)
        except Exception:  # 의존성·무게가 없으면 M6 없이 동작
            LOGGER.warning("텍스트 극성 모델을 올리지 못했다. 불일치 판정을 끈다.", exc_info=True)
            self._failed = True
        return self._loaded

    def probs(self, text: str) -> TextProbs | None:
        loaded = self._load()
        if loaded is None:
            return None
        import torch

        tokenizer, model = loaded
        enc = tokenizer([text], truncation=True, max_length=MAX_TOKENS, return_tensors="pt").to(self.device)
        with torch.inference_mode():
            neg, neu, pos = torch.softmax(model(**enc).logits.float(), -1)[0].tolist()
        return TextProbs(neg=neg, neu=neu, pos=pos)

    def p_neg(self, text: str) -> float | None:
        result = self.probs(text)
        return None if result is None else result.neg


class UnavailableTextAffect:
    """M6 없음. 항상 None."""

    def p_neg(self, text: str) -> float | None:
        return None

    def probs(self, text: str) -> TextProbs | None:
        return None


def default_text_affect() -> KlueTextAffect:
    from app.config import get_settings

    settings = get_settings()
    return KlueTextAffect(settings.text_affect_dir, settings.text_affect_device)
