"""사용자 한 턴 → 말소리 조각들 (파이프라인 설계 §2 한 턴의 흐름). Pipecat과 무관한 순수 조립층.

순서: 전사 → [위기 분류기(M15) + 키워드] → (S 동의 시) SER·M6·M8·M9·행동 표 → 프롬프트(system_v1)
     → Claude 스트림 → 머리 태그(위험·목소리) → 위기 상태 기계 → M13 스타일 → 문장 단위 TTS.
- 위기 분류기 L1·키워드 양성은 Claude를 부르지 않고 고정 스크립트(설계서 5⑨). Claude 태그 L1은 생성문을 버린다.
- 운율(M2, parselmouth)은 S 동의 턴에서 뽑아 말투별 세션 기준선(M5) + 집단 기준으로 z를 낸다(domain/prosody_z).
  응답 지연은 한벗 재생 끝 → 사용자 말 시작(pipecat_turn). parselmouth가 없으면 운율 없이 판정한다.
- 사용자 발화 원문은 로그에 남기지 않는다.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field, replace

from app.domain import crisis as crisis_domain
from app.domain.affect_turn import TurnAssessment
from app.domain.baseline import LevelStats, Prosody, SpeechLevel
from app.domain.checkin import CheckinAction, CheckinState, after_turn, confirm_threshold
from app.domain.context_model import GruWeights, PastTurn
from app.domain.crisis import Action, CrisisLevel, CrisisState, Signals
from app.domain.dialogue import (
    SAFETY_SCRIPT,
    affect_text,
    fill_system_prompt,
    parse_head,
    speech_level,
    split_sentences,
    turn_acts,
)
from app.domain.modes import Mode
from app.domain.prosody_z import TurnProsody, TurnZ, turn_z, updated_stats
from app.domain.rules import get_rules
from app.domain.voice_style import StyleTag, VoiceStyle, decide_style
from app.pipeline.processors.affect_judge import AffectJudge, TurnHistory, TurnInput
from app.pipeline.processors.prosody import extract as extract_prosody
from app.pipeline.processors.ser_lora import SAMPLE_RATE, SerLora
from app.services.base import CrisisClassifierClient, LLMClient, SerProbs, TextAffectClient, TTSClient

HISTORY_TURNS = 10
SPEAKING_RATE = 6.5  # 한벗 말 길이 추정(음절/초): M8 특징의 길이 칸용
SAFE_ACTIONS = {Action.SAFE_SCRIPT_SKIP_LLM, Action.DISCARD_AND_SAFE_SCRIPT, Action.PRESYNTH_SCRIPT_AND_CARD}


@dataclass(frozen=True)
class UserTurn:
    """턴 종료 시점의 입력: 16kHz mono 파형(-1~1)과 최종 전사."""

    wave: Sequence[float]
    text: str
    in_response_position: bool
    response_delay: float | None = None  # 한벗 재생 끝 → 사용자 말 시작(초). 첫 턴·모름은 None


@dataclass(frozen=True)
class SpokenChunk:
    """TTS 한 문장."""

    sentence: str
    audio: bytes
    style: VoiceStyle


@dataclass
class SessionMemory:
    """세션 안 상태(감정 추론은 세션 한정, D13)."""

    mode: Mode
    checkin: CheckinState
    crisis: CrisisState = field(default_factory=CrisisState)
    user_texts: list[str] = field(default_factory=list)
    p_neg_history: list[float] = field(default_factory=list)
    past_turns: list[PastTurn] = field(default_factory=list)
    previous_negative_topics: list[str] = field(default_factory=list)
    last_reply: str = ""
    voice_mention_allowed: bool = False
    last_action: CheckinAction | None = None
    last_crisis_action: Action = Action.NONE
    prosody_stats: dict[SpeechLevel, LevelStats] = field(default_factory=dict)  # 세션 한정(저장은 D21 동의 뒤)
    turn_index: int = 0


@dataclass(frozen=True)
class TurnDeps:
    """어댑터 묶음. ser가 None이면 S 동의 없음(감정 판단 끔)."""

    llm: LLMClient
    tts: TTSClient
    text_affect: TextAffectClient
    crisis: CrisisClassifierClient | None
    ser: SerLora | None
    gru: GruWeights | None
    system_template: str


def classifier_level(deps: TurnDeps, memory: SessionMemory, text: str) -> CrisisLevel | None:
    """M15 독립 분류기 → 단계. 없으면 None."""
    if deps.crisis is None:
        return None
    probs = deps.crisis.classify(memory.user_texts[-3:], text)
    if probs is None:
        return None
    return crisis_domain.classifier_level(probs.explicit, probs.implicit + probs.explicit)


def risk_number(level: CrisisLevel | None) -> int:
    """M9 행동 표의 위험 0~3 입력."""
    return {CrisisLevel.L1: 3, CrisisLevel.L2: 2}.get(level, 0) if level is not None else 0


@dataclass(frozen=True)
class FixedSer:
    """이번 턴에 한 번 계산한 SER 결과를 AffectJudge에 다시 건넨다(같은 턴에 모델을 여러 번 돌리지 않음)."""

    probs: SerProbs | None

    def available(self) -> bool:
        return self.probs is not None

    def predict(self, wave: Sequence[float]) -> SerProbs | None:
        return self.probs


def speech_level_enum(text: str) -> SpeechLevel:
    """M4 간이판(dialogue.speech_level) → 기준선 말투."""
    return SpeechLevel.JONDAEMAL if speech_level(text) == "존댓말" else SpeechLevel.BANMAL


def keyword_hit(text: str) -> bool:
    return any(keyword in text for keyword in get_rules().crisis_keywords)


class TurnRunner:
    """한 턴을 돌려 말소리 조각을 하나씩 내보낸다."""

    def __init__(self, deps: TurnDeps) -> None:
        self.deps = deps
        self._ser_probs: SerProbs | None = None  # 이번 턴 SER(한 번만 계산)
        self._prosody: TurnProsody | None = None  # 이번 턴 운율 원값(판정 뒤 기준선 갱신)

    async def run(self, turn: UserTurn, memory: SessionMemory) -> AsyncIterator[SpokenChunk]:
        level = classifier_level(self.deps, memory, turn.text)
        hit = keyword_hit(turn.text)
        self._ser_probs = self.deps.ser.analyze(turn.wave) if self.deps.ser is not None else None
        if hit or level is CrisisLevel.L1:
            state, crisis_action = crisis_domain.step(memory.crisis,
                                                      Signals(keyword_hit=hit, classifier_level=level))
            memory.crisis, memory.last_crisis_action = state, crisis_action
            async for chunk in self._speak_safety():
                yield chunk
            self._remember(turn, memory, None, SAFETY_SCRIPT, None)
            return
        assessment = self._assess(turn, memory, level)
        action = assessment.action if assessment is not None else None
        system = fill_system_prompt(
            self.deps.system_template, memory.mode, speech_level(turn.text), memory.voice_mention_allowed,
            affect_text(action), turn_acts(action, memory.voice_mention_allowed), self._memory_block(memory),
        )
        reply: list[str] = []
        async for chunk in self._reply(system, turn, memory, level, action):
            reply.append(chunk.sentence)
            yield chunk
        self._remember(turn, memory, assessment, " ".join(reply), action)

    def _assess(self, turn: UserTurn, memory: SessionMemory, level: CrisisLevel | None) -> TurnAssessment | None:
        if self.deps.ser is None:
            return None
        z = self._prosody_z(turn, memory)
        judge = AffectJudge(SerLora(FixedSer(self._ser_probs)), self.deps.text_affect, self.deps.gru)
        history = TurnHistory(recent_p_neg_text=memory.p_neg_history[-HISTORY_TURNS:],
                              past_turns=memory.past_turns[-HISTORY_TURNS:], previous_vli=[],
                              previous_negative_topics=memory.previous_negative_topics)
        turn_input = TurnInput(wave=turn.wave, text=turn.text, in_response_position=turn.in_response_position,
                               prosody_z=z.prosody_z, short_z=z.short_z, z_f0=z.z_f0,
                               risk_level=risk_number(level))
        tau = confirm_threshold(0, 0.0)
        return judge.judge(turn_input, history, memory.checkin, tau, get_rules().mismatch.s_u_initial)

    def _prosody_z(self, turn: UserTurn, memory: SessionMemory) -> TurnZ:
        """운율 원값 → z(갱신 전 기준선). 운율을 못 뽑으면 모두 None."""
        raw = extract_prosody(turn.wave, turn.text)
        if raw is None:
            self._prosody = None
            return TurnZ(prosody_z=None, short_z=None, z_f0=None)
        delay = turn.response_delay if turn.response_delay is not None else float("nan")
        self._prosody = TurnProsody(
            prosody=Prosody(response_delay=delay, pause_ratio=raw.pause_ratio, speech_rate=raw.speech_rate,
                            loudness=raw.loudness, f0=raw.f0, f0_range=raw.f0_range, strain=raw.strain),
            duration=raw.duration, final_lengthening=raw.final_lengthening)
        return turn_z(self._prosody, speech_level_enum(turn.text), memory.prosody_stats, memory.turn_index,
                      get_rules().mismatch)

    async def _reply(self, system: str, turn: UserTurn, memory: SessionMemory, level: CrisisLevel | None,
                     action: CheckinAction | None) -> AsyncIterator[SpokenChunk]:
        """Claude 스트림 → 머리 태그로 위기·스타일 결정 → 문장마다 TTS."""
        buffer, style, started = "", None, False
        async for piece in self.deps.llm.stream(system, turn.text):
            buffer += piece
            if not started:
                head = parse_head(buffer)
                if head is None:
                    continue
                style, started = await self._after_head(head.risk, head.style, memory, level, turn, action)
                if style is None:
                    async for chunk in self._speak_safety():
                        yield chunk
                    return
                buffer = head.body
            sentences, buffer = split_sentences(buffer)
            for sentence in sentences:
                if style is not None:
                    yield await self._speak(sentence, style, memory, turn)
        if not started:
            head = parse_head(buffer, final=True)
            if head is None:
                return
            style, _ = await self._after_head(head.risk, head.style, memory, level, turn, action)
            if style is None:
                async for chunk in self._speak_safety():
                    yield chunk
                return
            buffer = head.body
        if buffer.strip() and style is not None:
            yield await self._speak(buffer.strip(), style, memory, turn)

    async def _after_head(self, risk: CrisisLevel | None, tag: StyleTag | None, memory: SessionMemory,
                          level: CrisisLevel | None, turn: UserTurn,
                          action: CheckinAction | None) -> tuple[VoiceStyle | None, bool]:
        """위기 상태 기계를 돌리고 스타일을 정한다. 안전 스크립트로 가야 하면 (None, True)."""
        state, crisis_action = crisis_domain.step(memory.crisis, Signals(llm_tag=risk, classifier_level=level))
        memory.crisis, memory.last_crisis_action = state, crisis_action
        if crisis_action in SAFE_ACTIONS:
            return None, True
        probs = self._ser_probs
        confidence = None if probs is None else max(probs.neg, probs.neu, probs.pos)
        return decide_style(tag, confidence, action, state.in_safe_mode), True

    async def _speak(self, sentence: str, style: VoiceStyle, memory: SessionMemory, turn: UserTurn) -> SpokenChunk:
        previous = f"{memory.last_reply} {turn.text}".strip()
        audio = await self.deps.tts.synthesize(sentence, style, previous_text=previous)
        return SpokenChunk(sentence=sentence, audio=audio, style=style)

    async def _speak_safety(self) -> AsyncIterator[SpokenChunk]:
        style = decide_style(None, None, None, in_crisis=True)
        for sentence in split_sentences(SAFETY_SCRIPT + " ")[0]:
            audio = await self.deps.tts.synthesize(sentence, style)
            yield SpokenChunk(sentence=sentence, audio=audio, style=style)

    def _memory_block(self, memory: SessionMemory) -> str:
        """직전 사용자 말 3개만(원문은 세션 안에서만, 로그 금지)."""
        return "\n".join(f"- 사용자: {text}" for text in memory.user_texts[-3:])

    def _remember(self, turn: UserTurn, memory: SessionMemory, assessment: TurnAssessment | None, reply: str,
                  action: CheckinAction | None) -> None:
        user_probs = self.deps.text_affect.probs(turn.text)
        reply_probs = self.deps.text_affect.probs(reply) if reply else None
        probs = self._ser_probs
        ser = None if probs is None else (probs.neg, probs.neu, probs.pos)
        if user_probs is not None:
            memory.p_neg_history.append(user_probs.neg)
            memory.past_turns.append(PastTurn((user_probs.neg, user_probs.neu, user_probs.pos), ser, True,
                                              len(turn.wave) / SAMPLE_RATE))
        if reply_probs is not None:
            memory.past_turns.append(PastTurn((reply_probs.neg, reply_probs.neu, reply_probs.pos), None, False,
                                              len(reply.replace(" ", "")) / SPEAKING_RATE))
        if self._prosody is not None:
            memory.prosody_stats = updated_stats(self._prosody, speech_level_enum(turn.text), memory.prosody_stats,
                                                 get_rules().mismatch)
            self._prosody = None
        memory.turn_index += 1
        memory.user_texts.append(turn.text)
        memory.last_reply = reply
        memory.last_action = action
        memory.checkin = after_turn(replace(memory.checkin, in_safe_mode=memory.crisis.in_safe_mode), action)
