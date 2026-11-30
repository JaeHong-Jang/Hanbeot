"""한 턴 조립(TurnRunner): 가짜 어댑터로 위기 우회, 응답 태그, 확인 질문 스타일, 기억 갱신을 본다."""

from collections.abc import AsyncIterator

from app.domain.checkin import CheckinAction, CheckinState
from app.domain.crisis import Action
from app.domain.dialogue import SAFETY_SCRIPT
from app.domain.modes import Mode
from app.domain.voice_style import StyleKey
from app.pipeline.processors.ser_lora import SerLora
from app.pipeline.turn import SessionMemory, SpokenChunk, TurnDeps, TurnRunner, UserTurn
from app.services.base import RiskProbs, SerProbs
from app.services.fakes import FakeCrisis, FakeLLM, FakeSER, FakeTextAffect, FakeTTS

TEMPLATE = "[모드] {mode}\n[지금 상태] {affect_text}\n[이번 턴 행위] {turn_acts}\n[기억] {memory_block}"
SAFE = RiskProbs(none=0.9, distress=0.1, implicit=0.0, explicit=0.0)
TWO_SECONDS = [0.0] * 32000


class RecordingLLM(FakeLLM):
    def __init__(self, chunks: list[str]) -> None:
        super().__init__(chunks)
        self.systems: list[str] = []

    async def stream(self, system: str, user_text: str) -> AsyncIterator[str]:
        self.systems.append(system)
        async for chunk in super().stream(system, user_text):
            yield chunk


def memory() -> SessionMemory:
    return SessionMemory(mode=Mode.LISTEN, checkin=CheckinState(99, 0, 0, sensitive_consent=True, in_safe_mode=False))


def deps(llm: FakeLLM, tts: FakeTTS, *, crisis: RiskProbs = SAFE, ser: SerProbs | None = None,
         table: dict[str, float] | None = None) -> TurnDeps:
    return TurnDeps(llm=llm, tts=tts, text_affect=FakeTextAffect(table or {}), crisis=FakeCrisis(crisis),
                    ser=SerLora(FakeSER(ser)) if ser is not None else None, gru=None, system_template=TEMPLATE)


async def collect(runner: TurnRunner, turn: UserTurn, mem: SessionMemory) -> list[SpokenChunk]:
    return [chunk async for chunk in runner.run(turn, mem)]


async def test_normal_turn_streams_sentences_after_tags() -> None:
    llm, tts = RecordingLLM(["<risk>L0</risk>\n<<v:style=bright;i=0.9>>\n다행이다", ". 그래도 놀랐겠다."]), FakeTTS()
    mem = memory()
    chunks = await collect(TurnRunner(deps(llm, tts, table={"괜찮아!": 0.05})), UserTurn([], "괜찮아!", False), mem)
    assert [c.sentence for c in chunks] == ["다행이다.", "그래도 놀랐겠다."]
    assert all(c.style.key is StyleKey.WARM for c in chunks)  # SER 없음 → 확신 낮음 → warm
    assert "[모드] 들어줘" in llm.systems[0]
    assert mem.user_texts == ["괜찮아!"] and mem.last_reply == "다행이다. 그래도 놀랐겠다."
    assert mem.p_neg_history == [0.05]


async def test_classifier_l1_skips_llm_and_speaks_safety_script() -> None:
    llm, tts = RecordingLLM(["<risk>L0</risk>\n괜찮아."]), FakeTTS()
    crisis = RiskProbs(none=0.0, distress=0.0, implicit=0.1, explicit=0.9)
    mem = memory()
    chunks = await collect(TurnRunner(deps(llm, tts, crisis=crisis)), UserTurn([], "위험한 말", False), mem)
    assert llm.systems == []
    assert " ".join(c.sentence for c in chunks) == SAFETY_SCRIPT
    assert all(c.style.key is StyleKey.NEUTRAL for c in chunks)
    assert mem.crisis.in_safe_mode and mem.last_crisis_action is Action.SAFE_SCRIPT_SKIP_LLM


async def test_llm_l1_tag_discards_reply() -> None:
    llm, tts = RecordingLLM(["<risk>L1</risk>\n<<v:style=warm;i=0.8>>\n생성된 답."]), FakeTTS()
    mem = memory()
    chunks = await collect(TurnRunner(deps(llm, tts)), UserTurn([], "말", False), mem)
    assert " ".join(c.sentence for c in chunks) == SAFETY_SCRIPT
    assert mem.last_crisis_action is Action.DISCARD_AND_SAFE_SCRIPT


async def test_masked_okay_after_bad_event_leads_to_gentle_check_in() -> None:
    reply = "<risk>L0</risk>\n<<v:style=bright;i=0.9>>\n그래, 알겠어. 얘기하고 싶으면 들을게."
    llm, tts = RecordingLLM([reply]), FakeTTS()
    mem = memory()
    mem.p_neg_history = [0.95]  # 앞에서 발표 망친 얘기
    mem.last_reply = "많이 당황했겠다. 지금은 좀 어때?"
    sad = SerProbs(neg=0.9, neu=0.08, pos=0.02)
    chunks = await collect(TurnRunner(deps(llm, tts, ser=sad, table={"괜찮아": 0.1})),
                           UserTurn(TWO_SECONDS, "괜찮아", True), mem)
    assert mem.last_action is CheckinAction.CONFIRM
    assert "앞선 일에 기댄 열린 초대" in llm.systems[0]
    assert all(c.style.key is StyleKey.GENTLE_LOW for c in chunks)
    assert mem.checkin.turns_since_last_confirm == 0
