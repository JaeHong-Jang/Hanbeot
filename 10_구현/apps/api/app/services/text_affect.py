"""M6 텍스트 극성 어댑터 자리(설계 §3 M6).

학습·서비스가 같은 분류기여야 한다(설계 §4.3): 134 실험은 로컬 klue/roberta-base(11_실험 `ser.text_baseline`).
TODO: 그 모델(또는 국내 소형 분류기)을 서비스에 올린다. 그 전까지는 None → 불일치 판정을 하지 않는다(확인 질문 없음).
"""

from __future__ import annotations


class UnavailableTextAffect:
    """아직 연결 안 됨. 항상 None."""

    def p_neg(self, text: str) -> float | None:
        return None
