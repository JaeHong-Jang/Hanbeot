"""학습한 M9(cues + L, E002 §7) 무게 → API `rules.yaml`의 `mismatch_*` 값 + 동일성 검증 고정값.

domain 식(`app/domain/mismatch.py`)으로 옮기는 규칙:
  - VLI = Σ w_k·sign_k·z_k (sign: 속도·크기·F0 = −1, F0폭 = s_u(초기 −1), 나머지 +1)
    이므로 w_k = 학습값 / sign_k, w_v = 1
  - 학습 대상은 모두 축소어 턴(축소어 = 1)이라 w_m은 0.6을 두고 b = 학습 절편 − 0.6
  - VLI×ctx 항은 학습에 없어서 w_vc = 0. 학습은 평활 없는 VLI라 smooth_current = 1.0
  - full = 긴 턴 cues+L, no_ser = 짧은 턴 cues+L, no_ctx_model = 긴 턴 cues, minimal = 짧은 턴 cues
    (VLI 무게는 cues+L 것을 같이 쓰므로 no_ctx_model·minimal의 운율 부분은 근사다)
  - τ_확인 = fit 성인에서 고른 문턱(E002), τ_여지 = 확인+여지가 fit 성인 축소어 턴의 15%가 되는 문턱
고정값: 합성 입력 40개(134 값 아님)의 ml 점수 → API tests/fixtures/m9_learned_cases.json

사용: python -m mismatch.export_rules  (yaml 조각을 출력한다. rules.yaml에 직접 붙인다)
"""

from __future__ import annotations

import json
import math

import numpy as np
import yaml

from mismatch.build import REPO, RULES
from mismatch.models import read_table
from mismatch.train import LONG_CUES, OUT, SHORT_CUES, Fitted, scorer, subsets

SIGN_LONG = {"response_delay": 1, "pause_ratio": 1, "speech_rate": -1, "loudness": -1, "f0": -1, "f0_range": -1,
             "strain": 1}
SIGN_SHORT = {"response_delay": 1, "duration": -1, "final_lengthening": 1, "loudness": -1}
W_M = 0.6
DOOR_SHARE = 0.15


def combiner(w: list[float], n_cues: int, has_ser: bool, has_l: bool) -> dict[str, float]:
    """학습 무게 [운율 n개, (p_ser), ctx, body, (L), b] → domain CombinerWeights 사전."""
    rest = w[n_cues:]
    p_ser = rest.pop(0) if has_ser else 0.0
    ctx, body = rest.pop(0), rest.pop(0)
    hidden = rest.pop(0) if has_l else 0.0
    bias = rest.pop(0)
    return {"w_v": 1.0, "w_s": round(p_ser, 4), "w_c": round(ctx, 4), "w_m": W_M, "w_b": round(body, 4),
            "w_vc": 0.0, "w_l": round(hidden, 4), "b": round(bias - W_M, 4)}


def main() -> None:
    report = json.loads((OUT / "report.json").read_text(encoding="utf-8"))
    rules = yaml.safe_load(RULES.read_text(encoding="utf-8"))
    cues_l, cues = report["weights"]["cues_L"], report["weights"]["cues"]
    vli = {k: round(cues_l["long"][i] / SIGN_LONG[k], 4) for i, k in enumerate(LONG_CUES)}
    vli_short = {k: round(cues_l["short"][i] / SIGN_SHORT[k], 4) for i, k in enumerate(SHORT_CUES)}
    sets = {
        "full": combiner(list(cues_l["long"]), len(LONG_CUES), True, True),
        "no_ser": combiner(list(cues_l["short"]), len(SHORT_CUES), False, True),
        "no_ctx_model": combiner(list(cues["long"]), len(LONG_CUES), True, False),
        "minimal": combiner(list(cues["short"]), len(SHORT_CUES), False, False),
    }
    tau_confirm = report["models"]["cues_L"]["tau"]
    # yaml과 같은 소수 4자리 무게로 채점해야 API 점수와 1e-6 안에서 같다
    model = Fitted(long_w=np.round(np.array(cues_l["long"]), 4), short_w=np.round(np.array(cues_l["short"]), 4))
    score = scorer(model, "cues_L", rules)
    fit_rows = read_table("fit")
    adult = subsets(fit_rows)["adult"]
    m_adult = np.nan_to_num(np.array([score(r) for r in fit_rows])[adult], nan=0.0)
    tau_door = round(float(np.quantile(m_adult, 1 - DOOR_SHARE)), 4)
    snippet = {
        "mismatch_smooth_current": 1.0, "mismatch_tau_confirm": round(tau_confirm, 4),
        "mismatch_tau_door": tau_door, "mismatch_vli_weights": vli, "mismatch_vli_short_weights": vli_short,
        "mismatch_weight_sets": sets,
    }
    print(yaml.safe_dump(snippet, allow_unicode=True, sort_keys=False))
    print(f"# fit 성인: 확인 {np.mean(m_adult >= tau_confirm):.3f}, 확인+여지 {np.mean(m_adult >= tau_door):.3f}")
    rng = np.random.default_rng(11)
    cases = []
    for n in range(40):
        long_turn = n % 2 == 0
        row = {
            "duration": 3.0 if long_turn else 1.0, "p_ser": float(rng.uniform()) if long_turn else None,
            "p_nonneg_text": float(rng.uniform(0.3, 1.0)), "ctx_neg": float(rng.uniform()),
            "body": int(rng.uniform() < 0.2), "hidden_neg": float(rng.uniform()),
            "z": {k: float(rng.normal()) for k in {*LONG_CUES, *SHORT_CUES}},
        }
        m = score(row)
        cases.append(row | {"m": None if math.isnan(m) else m})
    fixture = REPO / "10_구현" / "apps" / "api" / "tests" / "fixtures" / "m9_learned_cases.json"
    fixture.write_text(json.dumps({"rules": snippet, "cases": cases}, ensure_ascii=False), encoding="utf-8")
    print(f"# fixture {len(cases)} cases → {fixture.name}")


if __name__ == "__main__":
    main()
