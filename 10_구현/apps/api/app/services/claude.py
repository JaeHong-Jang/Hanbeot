"""Claude API 스트리밍 어댑터 (LLMClient, L4).

- 공식 `anthropic` SDK의 `AsyncAnthropic().beta.messages.stream(...).text_stream`을 쓴다(voice extra 의존성).
- 모델 기본값 `claude-opus-5-5`, 음성 지연 때문에 effort `low`(설정 `claude_model`·`claude_effort`로 바꾼다).
- 거절(refusal) 대비 서버 쪽 대체 모델(`fallbacks: "default"`, 베타 `server-side-fallback-2026-07-01`)을 켠다.
- 시스템 프롬프트는 길고 거의 고정이라 `cache_control`로 캐싱한다. 바뀌는 `[지금 상태]` 블록은 끝에 있다.
- 인증: 설정(.env의 ANTHROPIC_API_KEY)을 넘긴다. 비어 있으면 SDK 기본 순서(환경 변수 → 프로필).
  pydantic 설정은 .env를 환경 변수로 내보내지 않으므로 SDK에 직접 넘겨야 한다. 키를 코드·로그에 쓰지 않는다.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

MAX_TOKENS = 4096  # 짧은 음성 답 + 적응형 사고 여유


class ClaudeClient:
    """LLMClient 구현. 클라이언트는 처음 쓸 때 만든다."""

    def __init__(self, model: str, effort: str, api_key: str = "") -> None:
        self.model = model
        self.effort = effort
        self._api_key = api_key
        self._client: Any = None

    def _get(self) -> Any:
        if self._client is None:
            from anthropic import AsyncAnthropic

            self._client = AsyncAnthropic(api_key=self._api_key) if self._api_key else AsyncAnthropic()
        return self._client

    async def stream(self, system: str, user_text: str) -> AsyncIterator[str]:
        """응답 텍스트 조각. 첫 줄들은 위험·목소리 태그(dialogue.parse_head가 뗀다)."""
        async with self._get().beta.messages.stream(
            model=self.model,
            max_tokens=MAX_TOKENS,
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": user_text}],
            output_config={"effort": self.effort},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        ) as stream:
            async for text in stream.text_stream:
                yield text


def default_claude() -> ClaudeClient:
    from app.config import get_settings

    settings = get_settings()
    return ClaudeClient(settings.claude_model, settings.claude_effort, settings.anthropic_api_key)
