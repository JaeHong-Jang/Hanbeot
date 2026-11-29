"""턴 판단 조립: 짧은 턴은 SER을 버리고, M8 L이 들어가며, 억제 규칙이 마지막에 걸린다."""

from app.domain.affect_turn import TurnSignals, assess_turn, mismatch_inputs, turn_vli
from app.domain.baseline import Prosody
from app.domain.checkin import CheckinAction, CheckinState
from app.domain.context_model import GruWeights, PastTurn
from app.domain.mismatch import ShortCues, WeightSet
from app.domain.rules import get_rules

RULES = get_rules()
LOW = Prosody(response_delay=1.8, pause_ratio=1.6, speech_rate=-0.9, loudness=-1.4, f0=-1.3, f0_range=-1.6,
              strain=1.5)
OPEN = CheckinState(turns_since_last_confirm=99, confirms_in_last_10=0, session_denials=0, sensitive_consent=True,
                    in_safe_mode=False)
H = 2
CONSTANT_GRU = GruWeights(  # 은닉이 0으로 남고 출력 편향만 남는 GRU → L = σ(2.0)
    weight_ih=tuple((0.0,) * 8 for _ in range(3 * H)), weight_hh=tuple((0.0,) * H for _ in range(3 * H)),
    bias_ih=(0.0,) * (3 * H), bias_hh=(0.0,) * (3 * H), out_weight=(0.0,) * H, out_bias=2.0)


def signals(duration: float, p_ser: float | None = 0.8, p_neg_text: float = 0.1, risk: int = 0) -> TurnSignals:
    return TurnSignals(
        text="괜찮아", duration_sec=duration, in_response_position=True, p_neg_text=p_neg_text, prosody_z=LOW,
        short_z=ShortCues(response_delay=1.0, duration=-1.0, final_lengthening=0.5, loudness=-1.0), p_ser=p_ser,
        z_f0=None, risk_level=risk, recent_p_neg_text=[0.2, 0.9],
        past_turns=[PastTurn((0.8, 0.1, 0.1), (0.7, 0.2, 0.1), True, 3.0)], previous_vli=[],
        previous_negative_topics=[])


def test_short_turn_drops_ser_and_uses_short_vli() -> None:
    short = signals(1.0)
    inputs = mismatch_inputs(short, turn_vli(short, -1.0, RULES), 0.5, RULES)
    assert inputs.p_ser is None
    assert inputs.ctx_neg == 0.9
    assert inputs.flags.minimizer


def test_long_turn_full_weight_set_with_context_model() -> None:
    result = assess_turn(signals(3.0), OPEN, RULES.mismatch.tau_confirm, -1.0, CONSTANT_GRU)
    assert result.hidden_neg is not None and abs(result.hidden_neg - 0.8808) < 1e-3
    assert result.score is not None and result.score.weight_set is WeightSet.FULL


def test_without_context_model_falls_back() -> None:
    result = assess_turn(signals(3.0), OPEN, RULES.mismatch.tau_confirm, -1.0, None)
    assert result.hidden_neg is None
    assert result.score is not None and result.score.weight_set is WeightSet.NO_CTX_MODEL


def test_negative_text_is_not_mismatch_and_crisis_overrides() -> None:
    assert assess_turn(signals(3.0, p_neg_text=0.9), OPEN, 0.2, -1.0, None).score is None
    assert assess_turn(signals(3.0, risk=2), OPEN, 0.2, -1.0, None).action is CheckinAction.CRISIS


def test_suppression_applies_last() -> None:
    no_consent = CheckinState(99, 0, 0, sensitive_consent=False, in_safe_mode=False)
    result = assess_turn(signals(3.0), no_consent, 0.0, -1.0, CONSTANT_GRU)  # 문턱 0이면 원래는 확인
    assert result.action is CheckinAction.ACCEPT
