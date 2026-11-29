"""affect_judge·ser_lora 프로세서: 어댑터 결과를 domain에 넘기고, 없으면 판정하지 않는다."""

from app.domain.checkin import CheckinState
from app.domain.rules import get_rules
from app.pipeline.processors.affect_judge import AffectJudge, TurnHistory, TurnInput
from app.pipeline.processors.ser_lora import SerLora
from app.services.base import SerProbs
from app.services.fakes import FakeSER, FakeTextAffect
from app.services.ser_lora import LoraSer

OPEN = CheckinState(99, 0, 0, sensitive_consent=True, in_safe_mode=False)
HISTORY = TurnHistory(recent_p_neg_text=[0.9], past_turns=[], previous_vli=[], previous_negative_topics=[])


def turn(seconds: float) -> TurnInput:
    return TurnInput(wave=[0.0] * int(seconds * 16000), text="괜찮아", in_response_position=True, prosody_z=None,
                     short_z=None, z_f0=None, risk_level=0)


def test_ser_skips_short_turns() -> None:
    fake = FakeSER(SerProbs(0.7, 0.2, 0.1))
    assert SerLora(fake).analyze([0.0] * 16000) is None
    assert fake.calls == 0
    assert SerLora(fake).analyze([0.0] * 32000) == SerProbs(0.7, 0.2, 0.1)


def test_judge_uses_ser_probability() -> None:
    judge = AffectJudge(SerLora(FakeSER(SerProbs(0.9, 0.05, 0.05))), FakeTextAffect({"괜찮아": 0.1}), None)
    result = judge.judge(turn(3.0), HISTORY, OPEN, get_rules().mismatch.tau_confirm, -1.0)
    assert result is not None and result.score is not None
    without_ser = AffectJudge(SerLora(FakeSER(None)), FakeTextAffect({"괜찮아": 0.1}), None)
    other = without_ser.judge(turn(3.0), HISTORY, OPEN, get_rules().mismatch.tau_confirm, -1.0)
    assert other is not None and other.score is not None
    assert result.score.m > other.score.m  # SER 부정 확률이 높으면 M이 오른다


def test_no_text_polarity_means_no_judgement() -> None:
    judge = AffectJudge(SerLora(FakeSER(None)), FakeTextAffect({}), None)
    assert judge.judge(turn(3.0), HISTORY, OPEN, 0.2, -1.0) is None


def test_lora_ser_unavailable_without_model_files(tmp_path) -> None:
    client = LoraSer(str(tmp_path / "missing"), device="cpu")
    assert not client.available()
    assert client.predict([0.0] * 32000) is None
