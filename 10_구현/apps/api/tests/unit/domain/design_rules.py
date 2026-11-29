"""설계 v1.2 §4 출발값(학습 전). 설계 문서의 계산 예시(§6)를 재현하는 테스트가 쓴다.

운영 값(rules.yaml)은 2026-11-30부터 134 학습값이라 예시 숫자와 다르다(test_m9_learned.py가 학습값을 검증).
"""

from dataclasses import replace

from app.domain.rules import CombinerWeights, Rules, VliShortWeights, VliWeights, get_rules


def _set(w_s: float, w_l: float) -> CombinerWeights:
    return CombinerWeights(w_v=1.0, w_s=w_s, w_c=1.2, w_m=0.6, w_b=0.5, w_vc=0.8, w_l=w_l, b=-2.6)


DESIGN_MISMATCH = replace(
    get_rules().mismatch,
    tau_confirm=0.70,
    tau_door=0.45,
    smooth_current=0.6,
    vli_weights=VliWeights(response_delay=0.17, pause_ratio=0.17, speech_rate=0.16, loudness=0.20, f0=0.15,
                           f0_range=0.10, strain=0.05),
    vli_short_weights=VliShortWeights(response_delay=0.40, duration=0.20, final_lengthening=0.20, loudness=0.20),
    weight_sets={"full": _set(0.8, 1.5), "no_ser": _set(0.0, 1.5), "no_ctx_model": _set(0.8, 0.0),
                 "minimal": _set(0.0, 0.0)},
)
DESIGN_RULES: Rules = replace(get_rules(), mismatch=DESIGN_MISMATCH)
