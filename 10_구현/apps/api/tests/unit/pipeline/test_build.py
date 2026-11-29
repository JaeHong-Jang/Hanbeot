from app.domain.consent import Consent
from app.domain.modes import Mode
from app.pipeline.build import SessionContext, build_pipeline
from app.pipeline.events import TurnEvent


def test_pipeline_includes_ser_only_with_sensitive_consent() -> None:
    full = SessionContext("u", Mode.LISTEN, Consent(basic=True, voice=False, sensitive=True))
    basic = SessionContext("u", Mode.LISTEN, Consent(basic=True, voice=False, sensitive=False))
    assert {"ser_lora", "affect_judge"} <= set(build_pipeline(full))
    assert not {"ser_lora", "ser_emotion2vec", "affect_judge"} & set(build_pipeline(basic))
    assert build_pipeline(basic)[:2] == ["vad_turn", "stt_rtzr"]


def test_ttfa() -> None:
    assert TurnEvent(1, 1000, 1850).ttfa_ms == 850


def test_emotion2vec_backend_is_fallback(monkeypatch) -> None:
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "ser_backend", "emotion2vec")
    full = SessionContext("u", Mode.LISTEN, Consent(basic=True, voice=False, sensitive=True))
    assert "ser_emotion2vec" in build_pipeline(full)
