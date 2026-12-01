"""설정. 비밀값은 .env에서만 읽는다 (코딩 규약 §4)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    """환경 변수 → 설정. 코드에 비밀값을 쓰지 않는다."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    anthropic_api_key: str = ""
    rtzr_client_id: str = ""
    rtzr_client_secret: str = ""
    typecast_api_key: str = ""
    database_url: str = "postgresql+asyncpg://hanbeot:hanbeot@localhost:5432/hanbeot"
    voice_enabled: bool = False  # True일 때만 Pipecat을 import한다
    # SER: "lora"(Whisper-large-v3 + LoRA, E001) | "emotion2vec"(옛 스텁). 모델 파일은 git 밖(11_실험/runs)
    ser_backend: str = "lora"
    ser_lora_dir: str = str(REPO / "11_실험" / "runs" / "finetune" / "whisper_lora_r32_1000h_aux7")  # E006
    ser_device: str = "cuda"
    # M8 맥락 모델 무게(E002 §7). 없으면 L 없이 판정
    context_gru_path: str = str(REPO / "11_실험" / "runs" / "mismatch" / "context_gru.json")
    # 독립 위기 분류기(M15): 로컬 LLM 4비트. 프롬프트는 실험과 같은 파일
    crisis_model_id: str = "Qwen/Qwen3.5-9B"
    crisis_prompt_path: str = str(REPO / "03_에이전트" / "prompts" / "crisis_classifier_v0.txt")
    # M6 텍스트 극성: 11_실험 B1 klue/roberta-base(134 정답 전사로 학습). 무게는 git 밖
    text_affect_dir: str = str(REPO / "11_실험" / "runs" / "probe" / "text_klue" / "model")
    text_affect_device: str = "cpu"
    # Claude(L4). 기본은 claude-opus-5-5, 음성 지연 때문에 effort low. 바꾸려면 .env
    claude_model: str = "claude-opus-5-5"
    claude_effort: str = "low"
    system_prompt_path: str = str(REPO / "03_에이전트" / "prompts" / "system_v1.md")
    # Typecast TTS(설계 §5.3). voice_id는 위로용으로 고른 목소리(tonedown·normal 지원)
    typecast_base_url: str = "https://api.typecast.ai"
    typecast_voice_id: str = ""
    typecast_model: str = "ssfm-v31"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Settings 싱글턴."""
    return Settings()
