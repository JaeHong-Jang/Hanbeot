"""파이프라인 조립. 프로세서 순서는 여기 한 곳 (README §2)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from app.config import get_settings
from app.domain.consent import Consent, Feature, allowed_features
from app.domain.modes import Mode

if TYPE_CHECKING:
    from app.pipeline.turn import TurnDeps


@dataclass(frozen=True)
class SessionContext:
    """세션 하나의 조립 입력."""

    user_id: str
    mode: Mode
    consent: Consent


def build_pipeline(session: SessionContext) -> list[str]:
    """설계서 4.1 구성도 순서대로 프로세서 이름을 돌려준다.

    transport.input
     → vad_turn (Silero VAD + Smart Turn v3, 발화 종료 시각 기록)
     → stt_rtzr (partial → MemoryPrefetch)
     → [ser_lora | ser_emotion2vec, prosody, affect_judge]  (민감정보 S 동의 시에만)
        ser_lora = Whisper-large-v3 + LoRA(E001, 설정 ser_backend="lora" 기본), emotion2vec는 예비
        affect_judge = M8 맥락 → M9 불일치 → 행동 표(v1 detect_mismatch 대체, 2026-11-30)
     → keyword_gate (위험 키워드 → 즉시 안전 스크립트)
     → context_builder (모드 + 기억 블록 + 음성 단서)
     → llm_claude (첫 줄 위험 태그)
     → risk_tag_parser (L1 폐기·스크립트 / L0·L2 태그 제거)
     → tts_typecast (문장 단위)
     → transport.output
    backchannel은 미확정(P1)이라 넣지 않는다.
    """
    features = allowed_features(session.consent)
    names = ["vad_turn", "stt_rtzr"]
    if Feature.SER in features:
        names += [ser_processor_name(), "prosody", "affect_judge"]
    names += ["keyword_gate", "context_builder", "llm_claude", "risk_tag_parser", "tts_typecast"]
    if get_settings().voice_enabled:
        _wire_pipecat(names)
    return names


def ser_processor_name() -> str:
    """설정의 SER 백엔드 → 프로세서 이름."""
    return "ser_lora" if get_settings().ser_backend == "lora" else "ser_emotion2vec"


def _wire_pipecat(names: list[str]) -> None:
    """Pipecat 설치 확인. 실제 조립은 `make_turn_processor`(전송·VAD·STT는 실행부가 앞뒤에 붙인다)."""
    try:
        import pipecat  # noqa: F401
    except ImportError:
        return


def make_turn_deps(session: SessionContext) -> TurnDeps:
    """설정으로 실제 어댑터를 만든다. S 동의가 없으면 SER·감정 판단을 끈다(Feature.SER)."""
    from pathlib import Path

    from app.pipeline.processors.ser_lora import SerLora
    from app.pipeline.turn import TurnDeps
    from app.services.claude import default_claude
    from app.services.context_model import load_context_weights
    from app.services.crisis_classifier import default_crisis_classifier
    from app.services.ser_lora import default_ser_client
    from app.services.text_affect import default_text_affect
    from app.services.typecast import default_typecast

    settings = get_settings()
    sensitive = Feature.SER in allowed_features(session.consent)
    return TurnDeps(
        llm=default_claude(),
        tts=default_typecast(),
        text_affect=default_text_affect(),
        crisis=default_crisis_classifier(),
        ser=SerLora(default_ser_client()) if sensitive else None,
        gru=load_context_weights(settings.context_gru_path) if sensitive else None,
        system_template=Path(settings.system_prompt_path).read_text(encoding="utf-8"),
    )


def make_turn_processor(session: SessionContext) -> Any:
    """voice_enabled일 때 Pipecat 프로세서(HanbeotTurnProcessor) 하나를 만든다."""
    from app.domain.checkin import CheckinState
    from app.pipeline.pipecat_turn import HanbeotTurnProcessor
    from app.pipeline.turn import SessionMemory, TurnRunner

    sensitive = Feature.SER in allowed_features(session.consent)
    memory = SessionMemory(mode=session.mode, checkin=CheckinState(
        turns_since_last_confirm=99, confirms_in_last_10=0, session_denials=0, sensitive_consent=sensitive,
        in_safe_mode=False))
    return HanbeotTurnProcessor(TurnRunner(make_turn_deps(session)), memory)
