"""rules.yaml의 학습 M9 값(E002 §7 cues + L)이 11_실험 채점기와 같은 점수를 내는가.

고정값은 `python -m mismatch.export_rules`가 합성 입력 40개로 만든다(134 값 아님).
"""

import json
from pathlib import Path

import pytest

from app.domain.baseline import Prosody
from app.domain.minimizers import CueFlags
from app.domain.mismatch import MismatchInputs, ShortCues, mismatch_score, vli_short, vli_turn
from app.domain.rules import get_rules

FIXTURE = json.loads((Path(__file__).parents[2] / "fixtures" / "m9_learned_cases.json").read_text(encoding="utf-8"))
RULES = get_rules().mismatch


def test_rules_yaml_holds_exported_values() -> None:
    exported = FIXTURE["rules"]
    assert RULES.tau_confirm == exported["mismatch_tau_confirm"]
    assert RULES.tau_door == exported["mismatch_tau_door"]
    assert RULES.smooth_current == exported["mismatch_smooth_current"]
    assert vars(RULES.vli_weights) == exported["mismatch_vli_weights"]
    assert vars(RULES.vli_short_weights) == exported["mismatch_vli_short_weights"]
    assert {name: vars(w) for name, w in RULES.weight_sets.items()} == exported["mismatch_weight_sets"]


def to_inputs(case: dict) -> MismatchInputs:
    z = case["z"]
    if case["p_ser"] is not None:  # 긴 턴: full 세트
        prosody = Prosody(**{k: z[k] for k in ("response_delay", "pause_ratio", "speech_rate", "loudness", "f0",
                                                  "f0_range", "strain")})
        vli = vli_turn(prosody, RULES.s_u_initial, RULES.vli_weights)
    else:  # 짧은 턴: no_ser 세트
        vli = vli_short(ShortCues(response_delay=z["response_delay"], duration=z["duration"],
                                  final_lengthening=z["final_lengthening"], loudness=z["loudness"]),
                        RULES.vli_short_weights)
    flags = CueFlags(minimizer=True, body_complaint=bool(case["body"]), repeated_topic=False)
    return MismatchInputs(p_nonneg_text=case["p_nonneg_text"], vli=vli, p_ser=case["p_ser"], ctx_neg=case["ctx_neg"],
                          hidden_neg=case["hidden_neg"], flags=flags)


@pytest.mark.parametrize("case", FIXTURE["cases"])
def test_domain_score_matches_ml_scorer(case: dict) -> None:
    result = mismatch_score(to_inputs(case))
    if case["m"] is None:
        assert result is None
    else:
        assert result is not None
        assert result.m == pytest.approx(case["m"], abs=1e-6)
