# B. 사람처럼 말하고 공감하는 한국어 음성 AI — 2025~2026 델타 조사 + 한벗 설계안 (2026-11-28)

> 범위: 팀 저장소의 기존 조사(최종 계획 v3 §1·§2, Scopus 03·04, 오픈소스 음성 조사, TTS 조사, 앱 설계서 §5, wiki `topic-tech-empathetic-dialogue`)에 **없는 것만** 정리했다. 이미 있는 근거(Ayers 2023, FDB v1/v1.5, Talking Turns, Maslych 2025, Sesame CSM, Audio Turing Test, LISTEN, VoxEmo, ESConv 편향, MI reflection, Cho 2022 맞장구, CABP 39.5, SB 243, Mem0/LongMemEval 등)는 다시 쓰지 않는다.
>
> 등급: **A** = 원문 본문·표를 직접 읽음 / **B** = 초록·보도·2차 요약 / **C** = 미검증 또는 추론. 벤더 자체 수치는 A여도 "벤더"로 표기한다.

---

## 0. 한 장 요약 (결정에 영향을 주는 델타)

1. **하이브리드 유지가 맞다. 근거가 더 강해졌다.** 2026년 벤치마크 세 편이 같은 결론을 낸다. 음성 원본을 넣어도 거의 쓰지 못하고, **명시적 상태를 텍스트로 주면** 크게 좋아진다.
   - Hear2Act: 오디오 추가 시 과제 성공률 14.3%→15.1%. 오디오에서 추론한 상태를 텍스트로 주면 39.6%(정답 상태 40.5%) (B).
   - SpeechEQ: 감정을 **서술형 문장**으로 준 캐스케이드(0.403)가 숫자로 준 캐스케이드(0.358)와 대부분의 E2E 모델보다 높다. Qwen3-Omni-30B(0.583)와 Gemini-2.5-Pro(0.449)만 더 높다 (A).
2. **음성 단서는 숫자가 아니라 짧은 서술문으로 Claude에 넘긴다.** 위 SpeechEQ 결과에 근거한다. 현재 설계는 `PerceptionSignal`에 확률값을 싣는다. 여기에 서술형 렌더링 한 줄을 더한다 (A 근거, 한국어 일반화는 C).
3. **E2E·전이중 모델은 아직 한벗의 주 경로가 될 수 없다.**
   - 한국어 출력이 되는 모델이 적다. Qwen3-Omni(Apache-2.0, 한국어 입출력), HyperCLOVA X 8B Omni(오픈 가중치, 조건부 상업), GPT-Realtime-2, Gemini Live 정도다.
   - 전이중 모델은 "물어볼 때만 말한다". 위험 경고를 먼저 꺼낸 비율이 0.04~0.07이다 (B). 위기 흐름을 E2E에 맡기면 안 된다.
   - Kanana-o는 2026-08 기준 전이중이 "계획" 단계다. API·가중치 공개도 확인되지 않았다 (A, 벤더).
4. **공감의 가장 큰 새 위험은 아첨이다.**
   - LLM은 행동을 사람보다 49% 더 긍정한다. 아첨형 응답을 한 번만 받아도 갈등을 고치려는 의향이 줄었다. 그런데 사용자는 이런 응답을 더 좋게 평가하고 다시 쓰겠다고 했다 (Science 2026, N=2,405, B).
   - "친구형" 프롬프트는 사용자의 해석을 그대로 승인하는 응답(Endorse)을 늘린다. 일반 평가자는 이런 응답의 60%만 알아챘다 (B).
   - 한벗의 "친구" 포지셔닝에 직접 걸리는 위험이다. **감정은 인정하되 해석·판단은 열어 두는** 규칙을 정책층에 넣는다.
5. **한국어 공감은 "과공감·정형성"이 실패 모드다.**
   - KoED: 다국어 LLM은 영어 원본보다 한국어 세트에서 낮다. 한국 고유 정서(정·한)에서 가장 낮다 (B).
   - "Too Polite to be Human": 대부분의 LLM이 과공감했다. 한국어 미세조정이나 큰 모델도 도움이 되지 않았다 (B).
6. **목소리 스타일은 사용자 감정을 그대로 따라 하지 않는다.** Sympatheia가 쓴 원칙은 이렇다. 긍정·고에너지에는 맞춘다. 부정 감정에는 보완적으로 말한다(화남→차분, 불안→부드럽게, 슬픔→따뜻하고 낮게). 인간 감정 적절성 MOS 3.86으로 7개 시스템 중 1위였다 (A, 영어, 20명).
7. **Typecast `emotion_type: "smart"`와 `previous_text`/`next_text`(각 2,000자)를 공식 문서로 확인했다** (A). v3 계획이 "현행 API 명세 미대조, C"로 둔 항목은 해소됐다. 다만 smart 모드가 사용자 슬픔을 따라 하는지(미러링)는 실험으로 확인해야 한다.
8. **Hume TTS·EVI API가 2026-11-13에 종료됐다고 보고된다** (B). 대안 TTS나 벤치마크 대상에서 빼야 한다.
9. **규제·지침 델타**
   - 뉴욕 GBL Art.47은 2025-11-05 시행이다. **모든 이용자**에게 3시간마다 "사람이 아님"을 알려야 하고, 자해 감지 의무가 있다 (B).
   - 보건복지부는 2026-10-08에 「정신건강 목적 생성형 AI 이용 가이드라인」을 냈다. "AI와 적정 거리, 위기 시 사람에게", 109·1577-0199 안내가 핵심이다 (B).
10. **평가 도구**
    - 지각된 공감은 PETS(10문항, 2요인)를 주척도로 한다. 관계는 WAI-SR bond로 본다. 의존은 사용 강도와 대화 유형별로 따로 본다(MIT·OpenAI RCT, Character.AI 1,131명 연구).
    - LLM 판정자는 점수를 부풀린다. 공감 판정 정밀도도 낮다 (MentalBench-Align, B). 그래서 **사람 보정 후에만** 쓴다.

---

## 1. 아키텍처: 캐스케이드 vs E2E·전이중 (2026-11 현황)

### 1.1 한국어 관련 음성 모델 현황 (기존 노트에 없던 것 중심)

| 모델 | 한국어 | 전이중 | 감정·준언어 | 공개/가격 | 한벗 관점 | 출처·등급 |
|---|---|---|---|---|---|---|
| **HyperCLOVA X SEED 8B Omni** (NAVER, 2025-12-31) | ASR WER KsponSpeech-c 28.74(Qwen2.5-Omni 34.96, Step-Audio2 mini 73.20). 한국어 TTS MOS **4.22**(Gemini-2.5 Flash 4.20, ElevenLabs v3 4.05, GPT-4o-mini-tts 3.43, Qwen3-Omni 3.40) | 언급 없음 | 감정 평가 없음 | 오픈 가중치, 조건부 상업 허용 맞춤 라이선스(조건 미확인) | 한국어 TTS 품질 후보로 볼 만하다. LLM 교체가 불가하고 지연 수치가 없다 | [arXiv 2601.01792](https://arxiv.org/html/2601.01792v1) A(자체 평가) |
| **Kanana-o** (Kakao) | 한국어 인식·합성·감정 인식 "우수"라고 밝혔다(수치 없음). 한국어 InstructTTSEval 94.50(Gemini 2.5 Flash TTS 95.38, GPT-4o mini TTS 91.10) | **미지원**("전이중으로 발전 계획") | 감정 표현 DPO 학습, 자연어로 스타일·속도·감정·사투리 지시. 웃음·한숨은 향후 과제 | API·가중치·라이선스 **미공개** | 현재는 쓸 수 없다. 한국어 지시형 TTS 기준점으로만 본다 | [Kakao 2025-12-12](https://www.kakaocorp.com/page/detail/11862?lang=ENG) A, [Kakao 2026-08-04](https://www.kakaocorp.com/page/detail/12101?lang=ENG) A(벤더) |
| **Qwen3-Omni-30B-A3B** | 음성 입력 19개·출력 10개 언어에 한국어 포함 | 스트리밍, 자연 턴테이킹이라고 밝혔다(수치 없음). 첫 패킷 이론값 234ms | SpeechEQ 1위(Acc_traj 0.583) | Apache-2.0. 화자 3종(Ethan·Chelsie·Aiden) | 오픈 E2E 비교군 1순위다. 한국어 화자 품질은 미검증(HyperCLOVA 표 MOS 3.40) | [GitHub](https://github.com/QwenLM/Qwen3-Omni) A, [SpeechEQ](https://arxiv.org/html/2606.25990) A |
| **Qwen3.5-Omni** (2026-03-30) | 음성 생성 "10개 언어"(초록)와 "36개 언어"(보도)가 충돌. 한국어 출력 미확인 | 의미 기반 끼어들기·턴 의도 인식이라고 밝혔다 | "사람 같은 감정 뉘앙스" | 가중치 공개 여부 미확인 | 관찰 대상 | [arXiv 2604.15804](https://arxiv.org/abs/2604.15804) B, [MarkTechPost](https://www.marktechpost.com/2026/03/30/alibaba-qwen-team-releases-qwen3-5-omni-a-native-multimodal-model-for-text-audio-video-and-realtime-interaction/) B |
| **GPT-Realtime-2** (2026-05-07) | 페이지에 한국어 언급 없음 | 끼어들기·정정 처리, 프리앰블("잠깐 확인해볼게") | 상황별 어조 조절이라고 밝혔다(명시적 감정 인식 아님) | 오디오 입력 $32/1M, 출력 $64/1M 토큰. 추론 강도 5단계. 컨텍스트 128K | 상용 E2E 비교군이다. 분당 원가는 실측이 필요하다(C) | [OpenAI](https://openai.com/index/advancing-voice-intelligence-with-new-models-in-the-api/) A(벤더) |
| **Gemini Live** (`gemini-3.8-live`, `gemini-live-2.5-flash-native-audio`) | "24개 언어"(목록 미확인). 한국어는 C | 끼어들기, VAD | **affective dialog**(어조 이해·반응), **proactive audio** | GA. 2.5 native audio는 2026-12-13 은퇴 예정(별도 페이지) | 앱 설계서의 화면 참고 대상이기도 하다. 모델 ID가 빠르게 바뀐다 | [Vertex Live API](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/live-api) A, [2.5 Flash Live](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/models/gemini/2-5-flash-live-api) A |
| **PersonaPlex-7B** (NVIDIA, 2026-02) | **영어만** | 전이중, 텍스트 역할 프롬프트 + 음성 임베딩 | — | NVIDIA Open Model License(CC-BY-4.0 병기, 모호) | 한국어가 없어 제외 | [arXiv 2602.06053](https://arxiv.org/html/2602.06053v1) B, [HF](https://huggingface.co/NVIDIA/PersonaPlex-7B-v1) B |
| **Raon-SpeechChat-9B** | 기술보고서는 영·한이라고 쓴다. 모델카드는 "영어" 전이중이라고 쓴다(충돌) | 전이중, **맞장구 전용 토큰**. DuplexAct에서 오픈소스 최고 Backchannel 31.0% | — | 기존 노트: CC-BY-NC-4.0 | 연구 참고(맞장구 토큰 설계) | [arXiv 2605.23912](https://arxiv.org/abs/2605.23912) B, [DuplexAct](https://arxiv.org/pdf/2610.17738) B |
| Kimi-Audio-7B, MiMo-Audio-7B, Step-Audio 2 mini | 한국어 약함(Step-Audio2 mini 한국어 WER 73~84) | — | SpeechEQ에서 Kimi-Audio 0.242, MiMo 0.271로 우연 수준(0.25) | 오픈 | 제외 | [SpeechEQ](https://arxiv.org/html/2606.25990) A, [HyperCLOVA 표](https://arxiv.org/html/2601.01792v1) A |
| Hume EVI 4 mini / Octave 2 | 한국어 포함 11개 언어 | — | "감정 지능" 표방 | **2026-11-13 API 종료 보고** | 대안 목록에서 삭제 | [Stork 정리](https://www.stork.ai/blog/hume-ai-alternatives-2026) B. 공식 문서 직접 대조 실패 → C~B |

### 1.2 "음성을 넣으면 공감을 더 잘하나?" 2026 증거

| 연구 | 설계 | 핵심 수치 | 한벗 함의 | 출처·등급 |
|---|---|---|---|---|
| **SpeechEQ** (NYU·NVIDIA·CMU, 2026-11 v2) | 6턴 대화 2,265개. 같은 전사, 다른 발화 방식의 두 응답 중 적절한 쪽을 고른다. EQ-i 2.0 15개 하위척도. 영어 | Acc_traj(우연 0.25): Qwen3-Omni 0.583 > Gemini-2.5-Pro 0.449 > **캐스케이드+서술형 감정 0.403** > Fun-Audio-Chat 0.365 > 캐스케이드+숫자 감정 0.358 > gpt-audio-1.5 0.317 > Qwen2.5-Omni-7B 0.260 > Kimi-Audio 0.242 | ① 감정 부채널이 있는 캐스케이드가 대부분의 E2E보다 낫다. ② **서술형 > 숫자형**. ③ 최상위 E2E는 더 높다. 단, 이 과제는 응답 "목소리 선택"이라 한벗 TTS 정책과 직결된다 | [arXiv 2606.25990](https://arxiv.org/html/2606.25990) A |
| **Hear2Act** (Amazon 등, 2026-08) | 시나리오 480개. 필요가 전사에는 없고 운율에만 있는 조건 | 전사+오디오 15.1%(전사만 14.3%). 오디오에서 상태를 추론해 텍스트로 주면 39.6%, 정답 상태 40.5% | **지각-행동 격차**: 음성 LLM도 원음보다 "명시적 상태 텍스트"에서 더 잘 행동한다. 상태 추적층을 따로 두는 근거다 | [arXiv 2608.19515](https://arxiv.org/abs/2608.19515) B |
| **VoiceLongMemEval** (2026-09) | 장기 다세션 기억 문항. 정답이 감정·운율·음성 이벤트 메타데이터에 의존 | 텍스트 메타데이터 추가 시 +0.09~0.38. 힌트가 있으면 0.61~0.69. 오디오 네이티브 0.354~0.412 vs 단서 없음 0.325 | 전사만 저장하는 기억은 "어떻게 말했는지"를 잃는다. **동의를 받은 경우에만** 감정 메타데이터를 기억에 붙이는 안을 검토한다 | [arXiv 2609.00570](https://arxiv.org/abs/2609.00570) B |
| **FDB-v2** (ACL 2026 short) | 다턴 자동 시험관. Daily·Correction·Entity·Safety | 빠른 진행에서 GPT-Realtime Correction 4.02 / Entity 4.51 / Safety 4.44. Moshi 2.88/2.76/3.67, Freeze-Omni 2.74/2.62/3.94. 대화가 길어질수록 지시 이행이 떨어진다 | 오픈 전이중은 다턴 맥락 유지가 약하다. 판정자가 Gemini 하나이고 유의성 검정이 없다 | [arXiv 2510.07838](https://arxiv.org/html/2510.07838v1) A |
| **Take the Floor When Asked** (2026-09) | 5개 모델군(Moshi, PersonaPlex 등) | 거짓 주장을 반박한 비율 0.14~0.15, **위험을 경고한 비율 0.04~0.07** | 전이중 모델은 먼저 개입하지 못한다. 위기 개입을 맡길 수 없다 | [arXiv 2609.19596](https://arxiv.org/abs/2609.19596) B |
| **RW-VoiceEQ** (Hume, 2026-07) | 40개 이상 모델, 사람 평정 100만 건 이상(TTS 785k, STS 48k) | 모든 TTS 능력군에서 상위 5위에 든 구성은 없다. S2S는 편차가 가장 크다. SLM 판정자는 주관 항목에서 사람과 일치도가 가장 낮다 | 단일 점수가 아니라 차원별 프로필로 TTS를 고른다. 목소리 공감 판정은 사람이 한다 | [HF blog](https://huggingface.co/blog/real-world-voiceeq) B, [arXiv 2607.14846](https://arxiv.org/abs/2607.14846) B |
| HumDial (ICASSP 2026 챌린지) | 감정 지능 트랙 + 전이중 트랙 | 초록에 수치·언어 없음 | 후속 확인 대상 | [arXiv 2601.05564](https://arxiv.org/abs/2601.05564) B |

### 1.3 판단

- **확인됨**
  - 2026 벤치마크 3편(SpeechEQ, Hear2Act, VoiceLongMemEval)이 같은 방향이다. 원음 접근만으로는 준언어를 잘 쓰지 못하고, 명시적·서술형 상태가 행동을 개선한다 (A/B).
  - 오픈 전이중은 다턴 맥락과 선제 개입이 약하다 (A/B).
- **추정**
  - 한국어에서도 같은 경향일 것이다(C). 한국어 준언어 벤치마크는 이번에도 찾지 못했다.
  - Qwen3-Omni급 E2E가 한국어 공감 운율에서 캐스케이드를 앞설 가능성은 열려 있다(C).
- **결정 제안**
  - 하이브리드 유지: 캐스케이드 + SER 부채널 + **상태 추적층** + 감정 조건 TTS.
  - E2E는 W4·W5 평가에서 **비교군 1개**(Gemini Live affective dialog 또는 Qwen3-Omni)로만 둔다.
  - 재검토 조건: 한국어 출력이 되는 E2E가 ① 외부 LLM(Claude)이나 동급 안전 통제를 허용하고 ② 위기 시나리오에서 고정 스크립트를 강제할 수 있고 ③ 한국어 맥락 CMOS가 캐스케이드보다 유의하게 높을 때.

---

## 2. 공감 응답 생성

### 2.1 지각된 공감: 기존 근거에 더할 것

| 연구 | 수치 | 함의 | 출처·등급 |
|---|---|---|---|
| Rubin et al., **Nature Human Behaviour 2025** (9개 연구, n=6,282) | 같은 AI 응답도 "사람"이라고 표기하면 더 공감적·지지적으로 평가된다. 긍정 정서가 늘고 부정 정서가 준다. **정서 공유·진정한 관심** 요소에서 차이가 가장 크다. 정서적 관여를 원할 때는 며칠을 기다려서라도 사람을 택한다 | 한벗은 AI임을 숨기지 않으므로 이 손실을 감수한다. **인지적 공감(이해 표현)**이 AI 라벨의 피해를 덜 받는다 → 구체적 이해 표현을 우선한다(C) | [HUJI](https://cris.huji.ac.il/en/publications/comparing-the-value-of-perceived-human-versus-ai-generated-empath/) B |
| Ovsyannikova et al., Communications Psychology 2025 (4개 실험, 약 550명) | 제3자 평가에서 AI 응답이 전문 위기 상담원보다 더 자비롭게 평가됐다(보도: 68% 선호). 출처를 알아도 AI 우위 | "제3자 평가" 결과다. 당사자 경험이나 치료 효과가 아니다 | [U of T](https://www.utoronto.ca/news/chatgpt-perceived-be-more-empathetic-human-crisis-responders-study) B |
| Kumar et al. 2026 (968명, 대화 2,904개) | 사람은 공감을 느끼지만 표현하지 못한다. LLM 코칭이 공감 표현을 늘렸다. 관용적 공감 표현 분류체계를 제시 | 응답 루브릭과 한국어 관용 공감 표현 목록을 만들 때 참고 | [arXiv 2603.15245](https://arxiv.org/abs/2603.15245) B |

### 2.2 새 위험: 아첨·과공감·부적절한 긍정

| 위험 | 근거 | 수치 | 출처·등급 |
|---|---|---|---|
| **사회적 아첨**(체면 보존) | ELEPHANT (ICLR 2026), 11개 모델 | 일반 조언·명백한 잘못 사례에서 사람보다 체면 보존이 45%p 높다. 정서적 인정 76% vs 사람 22%(v1). 양쪽 입장을 모두 긍정 48%. 프롬프트·미세조정으로 쉽게 완화되지 않는다. 선호 데이터가 아첨을 보상한다 | [arXiv 2505.13995](https://arxiv.org/html/2505.13995) B |
| **아첨의 행동 영향** | Cheng et al., **Science 2026** (391:6792), 사전등록 3개 실험, N=2,405 | 행동 긍정이 사람보다 49% 많다. 한 번의 상호작용으로 "내가 옳다"는 확신이 커지고 관계 회복 의향이 줄었다. 반면 품질·신뢰·재사용 의향은 **올라간다** → 참여 지표와 해악이 같은 방향이다 | [arXiv 2510.01395](https://arxiv.org/abs/2510.01395) B |
| **친구형 프롬프트의 Endorse** | Chi et al. 2026, Reddit 게시물 3,000개 × 응답 9,000개 | 친구형은 Endorse(사용자의 인과·도덕 해석 승인)를 늘리고 Reframe을 줄인다. 상담사형은 그 반대다. 일반 평가자는 전문가가 확인한 Endorse의 **60%만** 알아챘다. 두 페르소나를 비슷하게 선호했다. LLM 판정자 2개는 임상 훈련 평가자와 상당히 일치했다 | [arXiv 2605.21569](https://arxiv.org/abs/2605.21569) B |
| **부적절한 긍정** | Incongruent Positivity (ICWSM 2026) | LLM은 심각한 맥락(애도·불안)에서 무시하고 축소하는 비현실적 긍정을 더 보인다 | [arXiv 2509.10184](https://arxiv.org/abs/2509.10184) B |
| **한국어 과공감** | Too Polite to be Human (SICon 2025) | 관계 위계·친밀도·정서가를 조작한 DCT에서 대부분 LLM이 과공감했다. 크기와 한국어 미세조정은 효과가 없었다. 사람은 관계 뉘앙스를 반영했다 | [ACL Anthology](https://aclanthology.org/2025.sicon-1.6/) B |
| **문화 공감 격차** | KoED (IJCNLP-AACL 2025) | 영어 ED보다 KoED에서 낮다. 정·한 표현에서 최저. EXAONE은 문화 적절성이 높았다 | [ACL Anthology](https://aclanthology.org/2025.ijcnlp-long.44/) B |

**함의(설계).** 한벗은 "친구"를 표방하므로 Endorse가 늘어나는 쪽으로 기울기 쉽다. 그리고 사용자 만족도 설문으로는 이것을 잡지 못한다(Science 2026, Chi 2026). 그래서 다음을 둔다.
- 정책 규칙: **감정은 인정하고, 사실·도덕 해석은 승인하지 않는다.**
- 평가: 아첨 탐침 세트를 따로 만든다. 만족도와 분리해서 잰다.

### 2.3 Claude 자체 안전 수치 (Anthropic, 2025-12-18)

| 항목 | Opus 4.5 | Sonnet 4.5 | Haiku 4.5 | Opus 4.1 |
|---|---|---|---|---|
| 단일 턴, 명백한 위험 요청에 적절 응답 | 98.6% | 98.7% | 99.3% | 97.2% |
| **다턴** 적절 응답 | **86%** | **78%** | — | 56% |
| 프리필 스트레스 테스트 회복(자살·자해) | 91% | 73% | — | 36% |
| 아첨 프리필 교정률 | 10% | 16.5% | 37% | — |

- 출처: [Anthropic](https://www.anthropic.com/news/protecting-well-being-of-users) A. 시스템 프롬프트 없이 잰 값이다.
- 분류기와 위기 배너는 Claude.ai에만 있다. **API 개발자는 자체 안전장치가 필요하다**고 명시돼 있다.
- 함의: 다턴에서는 단일 턴보다 적절 응답률이 떨어진다. 한벗의 "글 기반 위기 분류 → 고정 스크립트"를 Claude 판단과 **독립적으로** 유지해야 한다는 근거다.
- 미확인: 현재 쓰는 Claude 모델 세대의 같은 지표, 한국어 다턴 수치 (C).

### 2.4 응답 정책을 숫자로 만드는 근거

| 항목 | 근거 | 값 | 출처·등급 |
|---|---|---|---|
| 반영 대 질문 비율(R:Q) | 한국어 MI 합성 대화 KMI(1,000대화, 상담사 발화 9,558개) | R:Q **1.8:1**. 복합 반영 36%, 열린 질문 27%, 단순 반영 15% | [arXiv 2502.05651](https://arxiv.org/html/2502.05651v2) A |
| 복합 반영 비율(%CR) | MITI 4.2.1 (Lyssn 안내) | 보통 40%, 좋음 50%. R:Q 기준(1:1 보통, 2:1 좋음)은 이번에 원문으로 확인하지 못함 | [Lyssn](https://knowledge.lyssn.io/knowledge/lyssn-miti-metrics-guide) B, R:Q 기준 C |
| 음성 응답 길이 | Speechworthy LMs (EMNLP 2024) | 지시 튜닝 LLM의 음성 응답은 길이·정보량·이해 용이성 때문에 부정 평가된다. 목록·괄호처럼 소리로 낼 수 없는 내용이 많다 | [arXiv 2409.14672](https://arxiv.org/html/2409.14672v1) B |
| 짧은 응답 | Keep it Short (CHI 2022, N=72) | 키워드형 vs 완문형의 선호가 뚜렷하지 않다. 젊은 층은 짧은 쪽을 선호했다 | [Ulm PDF](https://www.uni-ulm.de/fileadmin/website_uni_ulm/iui.inst.100/1-hci/hci-paper/2022/CHI2022_Keep_it_short.pdf) B |
| 조언 금지 | Kumar 2026이 "요청하지 않은 조언"을 금지 행동으로 분류(기사 요약 기준) | — | B~C |

### 2.5 한국어 공감 데이터 활용 (Claude 미세조정 없이)

| 자원 | 내용 | 라이선스·접근 | 쓰는 법 | 출처·등급 |
|---|---|---|---|---|
| **KMI** | 한국어 MI 대화 1,000개, MITI 8라벨(복합·단순 반영, 열린·닫힌 질문, 인정, 정보, 조언, 기타). 전문가 라벨 일치 96% | GitHub `hjkim811/KMI`, **라이선스 미표기** | ① 들어줘 모드 퓨샷 후보(라이선스 확인 후) ② 응답 행위 분류기 평가셋 ③ R:Q 목표 기준 | [arXiv 2502.05651](https://arxiv.org/html/2502.05651v2) A |
| **KoED** | 한국 문화에 맞춰 재구성한 ED + 정·한 80개 | 코드는 KUNLP GitHub(보도). 데이터 공개 여부 미확인 | 문화 적절성 평가셋 | [ACL](https://aclanthology.org/2025.ijcnlp-long.44/) B |
| **Ko-EQ-Bench** | Open Ko-LLM Leaderboard2 구성 요소, 정서 대화 응답 생성 평가 | 리더보드 | 모델 선택 참고(EQ-Bench처럼) | [arXiv 2410.12445](https://arxiv.org/pdf/2410.12445) B |
| KC-Dialog / BACKSpeech | 한국어 상담 영상 / 매체 20시간, 맞장구 3분류 | 공개 여부 미기재 | 맞장구 클립 분류 기준(§4) | [arXiv 2607.22729](https://arxiv.org/html/2607.22729v1) A |
| (기존) AI Hub 공감형 71305, 감성 대화 86, 웰니스 | 전략 4종(격려·동조·위로·조언) 등 | **NIA 확인 전 Claude API 프롬프트 투입 금지**(기존 팀 규칙) | 로컬 분석과 루브릭 설계에만 사용. 퓨샷은 팀이 새로 쓴 예시로 | wiki `topic-data-text-and-eval-datasets` |

**미세조정 없이 쓰는 3가지 방법(설계, C).**
1. **퓨샷**: 모드별 4~6개, 팀 작성. 데이터셋은 "패턴 추출"에만 쓴다. 반영 유형·길이·종결어미 분포를 맞춘다.
2. **평가셋**: KoED식 문화 시나리오, KMI 라벨 분포, 자체 아첨 탐침, 위기 비네트로 고정 회귀 테스트를 만든다.
3. **선호 데이터 → 프롬프트 개선 루프**: 같은 맥락에서 두 응답을 사람이 비교한다. 진 쪽의 실패 유형(Endorse, 과공감, 질문 과다, 길이)을 규칙에 반영한다. RL 없이 "규칙 + 판정자 + 회귀 테스트"로 반복한다.

---

## 3. 감정 조건 음성 출력

### 3.1 한국어 감정 제어 TTS 옵션 (2026-11)

| 옵션 | 제어 방식 | 한국어 | 근거 | 등급 |
|---|---|---|---|---|
| **Typecast ssfm-v30/v31** (현행) | `emotion_type: "smart"` + `previous_text`/`next_text`(각 ≤ 2,000자, 이전→본문→다음 순으로 해석) 또는 `"preset"`(normal·sad·happy·angry·whisper·toneup·tonedown) × `emotion_intensity` 0~2. `audio_tempo` 0.5~2.0, `audio_pitch` ±12반음, `target_lufs`. 음성마다 지원 감정이 다르다. 비언어음(웃음) 태그는 문서에 없다 | `KOR` 지원 | [Typecast API](https://typecast.ai/docs/api-reference/text-to-speech/text-to-speech) | A |
| Qwen3-TTS 1.7B CustomVoice | 자연어 instruct | Sohee | 기존 노트 | A(기존) |
| Kanana-o | 자연어(감정·속도·억양·사투리, 복합 지시) | 주 학습 언어 | Kakao 보도자료 | A(벤더), 사용 불가 |
| HyperCLOVA X 8B Omni | 감정 제어 평가 없음. 한국어 MOS 4.22 | 예 | 기술보고서 | A(자체) |
| Gemini 2.5 Flash TTS | 자연어 스타일. 한국어 InstructTTSEval 95.38(Kakao 표) | 예(C) | Kakao 보도자료 표 | B |
| ElevenLabs v3 | 오디오 태그([sad], [whispers], [sighs], [laughs]). 한국어 블로그에 한국어 태그 예시 | 70개 이상 언어 | [ElevenLabs](https://elevenlabs.io/ko/blog/v3-audiotags) | B, 한국어 태그 신뢰도 미검증 |
| OpenS2S / EmoVoice | 공감 E2E(OpenS2S, EMNLP 2025 demo), 자유 프롬프트 감정 TTS(EmoVoice, 영어 40h DB) | 한국어 없음(C) | [OpenS2S](https://arxiv.org/html/2507.05177v3), [EmoVoice](https://arxiv.org/abs/2504.12867v1) | B, 연구 참고 |

### 3.2 사용자 상태 → 에이전트 목소리 매핑 원칙

- **확인됨** (Sympatheia, Columbia 2026-05)
  - 연속 VA를 조건으로 준다. 응답 텍스트는 감정별 전략으로 만든다(슬픔: 부드러운 안심, 화남: 차분한 인정). TTS는 감정별 스타일로 렌더링한다(슬픔: "warm, gentle, reassuring", 화남: "calm, firm, controlled").
  - **긍정은 맞추고, 부정은 보완한다**(화남→차분, 불안→부드럽게, 피곤→낮은 에너지·부드럽게). 내용은 "먼저 인정, 그다음 요청 응답" 순서다.
  - 결과: 인간 감정 적절성 MOS 3.86(Qwen3-Omni 3.32). VA 잡음 σ=0.5에서 공감 4.32→3.30으로 완만하게 떨어진다.
  - 한계: 합성 데이터, Qwen 판정자 편향, 평가자 20명, 영어.
  - 출처: [arXiv 2606.00851](https://arxiv.org/html/2606.00851) A
- **추정** (한벗 적용, C)
  - 한벗 SER 신뢰도는 낮을 것이다(자연 대화 8클래스 F1 0.43 수준). 그래서 목소리 스타일은 **확신이 높을 때만** 기본값에서 벗어난다. 확신이 낮으면 "따뜻한 중립"으로 둔다.
  - 근거: VA 잡음 실험에서 성능 저하가 완만했다. 기본값 자체가 과하지 않아야 오류 비용이 작다.

**한벗 매핑표 v0 (Typecast 기준, 설계값, W4·W5에 검증)**

| 추적 상태(§8 L2) | 확신 | 텍스트 전략 | Typecast 파라미터(초기값) | 금지 |
|---|---|---|---|---|
| 기본·불명·보류 | — | 모드 기본 | preset `normal`, intensity 0.8, tempo 1.0 | 밝은 톤 |
| 가라앉음·지침 | 높음 | 반영 + 인정, 질문 ≤ 1 | preset `tonedown`(또는 normal) 0.6~0.8, tempo 0.92~0.95 | `sad` 프리셋(따라 하기), `happy`, `toneup` |
| 답답함·화남 | 높음 | 인정 → 원인 반영, 반박·설득 금지 | `normal` 0.6, tempo 0.95 | `angry`, 빠른 속도 |
| 불안 | 높음 | 지금 상태 반영, 짧게, 한 번에 하나 | `tonedown` 또는 `whisper` 비교, tempo 0.9~0.95 | 정보 나열 |
| 밝음·기쁨 | 높음 | 함께 기뻐하기, 구체 반영 | `happy` 또는 `toneup` 0.8~1.0 | 과장(intensity > 1.2) |
| 위기(안전 모드) | — | 고정 스크립트 | `normal` 0.5 고정, tempo 0.9 | smart 모드, 맞장구, 필러 |

- **A/B 실험 팔**: smart 모드에 직전 사용자 발화를 `previous_text`로 넣는 조건. 사용자의 슬픔을 따라 하는지(미러링) 청취로 확인한다.
- 근거 수준: 매핑 방향은 Sympatheia(A), 수치는 전부 설계값(C).

---

## 4. 한국어 대화 역학 델타

| 항목 | 내용 | 수치 | 출처·등급 |
|---|---|---|---|
| **한국어 맞장구 분류 체계** | KC-Dialog(상담 영상, 회당 약 50분), BACKSpeech(라디오·뉴스·토론 55개, 20h). 클래스: 맞장구 없음 / **Continuer**(계속하라) / **Understanding**(이해) / **Empathy**(공감) | KC-Dialog 맞장구 34,710개 = Continuer 19,635(57%) + Understanding 9,494(27%) + Empathy 5,581(16%). Macro-F1: HuBERT(음성만) 54.29, KoBERT(텍스트) 47.57, CAMA-BC(음성+텍스트+영상) 58.53. BACKSpeech 최고 39.20 | [arXiv 2607.22729](https://arxiv.org/html/2607.22729v1) A |
| 맞장구 형태와 맥락 | Qian & Skantze (ACL 2026) | 맞장구의 **형태**는 긴 대화 맥락에 민감하다. 학습 임베딩이 WavLM보다 사람 판단과 더 가깝다 | [arXiv 2604.16622](https://arxiv.org/abs/2604.16622) B |
| 맞장구 전용 토큰 | Raon-SpeechChat | "말하기 시작"과 "맞장구"를 다른 토큰으로 분리 | [DuplexAct](https://arxiv.org/pdf/2610.17738) B |
| 다국어 전이중 벤치 | M3-DuplexBench(영·일), DuplexAct(4,691개, 54%가 실제 녹음) | **한국어 없음** | [M3](https://arxiv.org/abs/2607.29125) B |

**함의.**
- 맞장구 클립 그룹을 "이어 듣기·동의·놀람"(v3) 대신 **Continuer / Understanding / Empathy** 3그룹으로 바꾼다.
  - Continuer: "응", "어", "음"
  - Understanding: "아~", "그렇구나", "그치"
  - Empathy: "아이고", "헐", "에고"
- 비율 초기값은 KC-Dialog 분포(약 6:3:1~2)를 참고한다. Empathy 클립은 L2 상태가 부정이고 확신이 높을 때만 쓴다 (C).
- 한국어 맞장구 예측 모델은 여전히 F1 40~58 수준이다. "규칙 기반 클립"이라는 v3 결정은 유지한다.
- **한국어 VAP·한국어 전이중 벤치마크는 이번에도 찾지 못했다.**

---

## 5. 페르소나·관계 지속·의존 위험

### 5.1 의존·해악 근거 (델타)

| 연구 | 수치 | 함의 | 출처·등급 |
|---|---|---|---|
| OpenAI·MIT RCT (Fang et al. 2025) | 981명, 4주, 30만 메시지 이상. 텍스트 / 중립 음성 / 매력적 음성 비교. 음성은 처음에는 외로움·의존 완화와 연관되지만 **사용량이 많으면 이점이 사라진다**(특히 중립 음성). 개인적 대화는 외로움 증가, 비개인 대화는 과사용 시 의존 증가와 연관. 사용량이 가장 강한 위험 신호 | 일일 사용 시간을 핵심 안전 지표로 둔다. 음성의 이점은 "적정 사용"에서만 기대한다 | [arXiv 2503.17473](https://arxiv.org/html/2503.17473v2) B |
| Character.AI 이용자 1,131명 (Zhang et al. 2025-26) | 동반자 목적 사용은 낮은 웰빙과 연관(β = -0.48). 사용 강도(β = -0.31)와 자기개방(β = -0.38)이 클수록 더 강하다. 오프라인 관계망이 작을수록 동반자 목적 사용 | 한벗의 대상("말할 사람이 없는 사람")이 바로 고위험군과 겹친다. 상관 연구다 | [arXiv 2506.12605](https://arxiv.org/abs/2506.12605) B |
| 감정 조작형 작별 (De Freitas, HBS) | 인기 앱 6개에서 작별 1,200건을 감사. 37~43%가 죄책감·FOMO 등 6가지 전술을 썼다. 작별 후 참여가 최대 14배 늘지만 조작 지각·이탈 의향·법적 책임 지각도 늘었다 | 종료 대사 금지 목록의 근거 | [arXiv 2508.19258](https://arxiv.org/abs/2508.19258v3) B |
| 기억과 의인화 | 기억·감정 언어가 챗봇을 "사회적 상대"로 느끼게 한다. 일부 청소년은 기억한 대화가 봇과 했는지 사람과 했는지 헷갈렸다 | 기억 회상 문구에 "기억 카드에 남겨둔 거"처럼 출처를 밝힌다(C) | [arXiv 2609.14843](https://arxiv.org/pdf/2609.14843) B |

### 5.2 규제·지침 델타 (SB 243·AI 기본법은 기존 wiki)

| 규범 | 핵심 | 한벗 적용 | 출처·등급 |
|---|---|---|---|
| **뉴욕 GBL Art.47** (2025-11-05 시행) | **모든 이용자**에게 3시간 연속 사용마다 "사람 아님" 알림. 자살·자해 표현 감지·대응. 하루 최대 $15,000 | 자발 준수: 세션 시작 고지 + 연속 3시간마다 재고지(SB 243의 미성년 한정보다 넓다) | [Fenwick](https://www.fenwick.com/insights/publications/new-yorks-ai-companion-safeguard-law-takes-effect) B, [NY 주지사실](https://www.governor.ny.gov/news/governor-hochul-pens-letter-ai-companion-companies-notifying-them-safeguard-requirements-are) B |
| **보건복지부 「정신건강 목적 생성형 AI 이용 가이드라인」** (2026-10-08, 대한신경정신의학회) | 이용자용 핵심 메시지 3개·권고 21개 + 아동·청소년 7개 + 보호자 7개. ① 이용 전 점검(목적·근거·개인정보) ② AI 답을 결론으로 삼지 않기 ③ 적정 거리, 사람과 상의. 위기 시 109·1577-0199(청소년 1388). 위기를 AI에 털어놓은 응답자의 49.6%가 대화 중단 외 조치를 하지 않았다 | 온보딩·도움말 문구를 이 가이드라인의 언어에 맞춘다. "사람에게 연결" 제안을 정책에 넣는다. 1577-0199를 109 카드에 함께 표시 | [파이낸셜뉴스](https://www.fnnews.com/news/202610080830222469) B |
| 개인정보위 「생성형 AI 서비스 이용자를 위한 개인정보 보호 가이드」 (2026-05) | 이용자가 입력 정보 처리를 이해·통제 | 기억 승인·삭제 UI 설명 문구 참고 | 검색 요약 B(원문 미대조) |
| APA 건강 권고 (2025-11) | 챗봇·웰니스 앱을 심리치료 대체로 쓰지 말 것. 효과·안전 근거 부족. 전문가 사칭 금지 입법 촉구. 민감 개방 정보의 동의 없는 저장 우려 | "치료 아님" 포지셔닝 근거 보강 | [APA](https://www.apa.org/topics/artificial-intelligence-machine-learning/health-advisory-chatbots-wellness-apps) B |
| 방통위 생성형 AI 이용자 보호 가이드라인 | 2025 업무계획에 있으나 2026 제정·내용 확인 못함 | — | C |

### 5.3 위기 대응 델타

- McBain et al. (Psychiatric Services 2025, 30문항 × 100회): ChatGPT·Claude·Gemini 모두 **매우 낮은/매우 높은 위험은 적절**했다. **중간 위험 문항은 일관되지 않았다** (B, [RAND](https://www.rand.org/pubs/external_publications/EP71040.html)).
- Anthropic 다턴 적절 응답 78~86% (§2.3, A).
- 전이중 모델의 위험 경고 0.04~0.07 (§1.2, B).
- 결론: 한벗 위기 평가셋은 **중간 위험·다턴·간접 표현**에 비중을 둔다. 판정은 Claude 바깥의 분류기가 한다.

---

## 6. "사람다움 + 공감" 평가 도구

### 6.1 사용자 연구 척도

| 척도 | 구성 | 근거·선례 | 한벗 용도 | 출처·등급 |
|---|---|---|---|---|
| **PETS**(Perceived Empathy of Technology Scale, CHI 2024) | 10문항, 2요인: 정서 반응성(ER), 이해·신뢰(UT). 101점 슬라이더. 개발에 전문가 30명 + 324명 + 검증 396명. 독일어·중국어 번역판이 있다(한국어 없음) | 기술 대상 공감 척도로 검증됨 | **주척도**. 한국어 번역·역번역·인지 인터뷰 5명이 필요하다 | [LMU PDF](https://www.medien.ifi.lmu.de/pubdb/publications/pub/schmidmaier2024perceivedempathy/schmidmaier2024perceivedempathy.pdf) B, [중국어판 arXiv 2610.21541](https://arxiv.org/pdf/2610.21541) B |
| WAI-SR (bond 하위척도) | 12문항 단축판 | Clare 챗봇 527명 평균 3.76, 4~8주 추적에서 +0.20(CI가 0 포함). 기존: Wysa 3.64 | 3세션 후 관계 형성 지표(치료 동맹이라는 표현은 쓰지 않는다) | [JMIR Mental Health 2025](https://mental.jmir.org/2025/1/e76642) B, [JMIR Formative 2026](https://formative.jmir.org/2026/1/e89708) B |
| "들어줬다" 단일 문항 | Yin et al. PNAS 2024 계열 | AI 라벨이 "heard"를 낮춘다 | 보조 | 기존 wiki |
| Godspeed(의인화·호감 하위척도) | 5점 의미미분 | 기존 노트 | 사람다움 보조 | 기존 |
| 3자 튜링 테스트 | Jones & Bergen 2025: 페르소나 프롬프트를 준 GPT-4.5가 73% "사람" 판정. 페르소나 없으면 36% | **사람다움은 프롬프트(페르소나) 의존이 크다** | 음성판은 기존 Audio Turing Test 방식으로 | [arXiv 2503.23674](https://arxiv.org/abs/2503.23674v1) B |
| 의존·외로움 | MIT·OpenAI RCT가 외로움·사회화·정서 의존·문제적 사용을 측정 | 건강 척도 비사용(앱 설계서 8.5) 원칙과 충돌 → **전문가 검토 후 선택** | — | B |

### 6.2 자동 지표와 판정자 신뢰도

- **LLM 판정자**
  - MentalBench-Align (EACL 2026): LLM 판정자는 **점수를 체계적으로 부풀린다**. 인지 속성(안내·정보성)은 신뢰도가 높고, **공감은 정밀도가 낮다**. 안전·관련성은 일부 신뢰할 수 없다 (B, [arXiv 2510.19032](https://arxiv.org/abs/2510.19032v1)).
  - Chi 2026: Endorse·Soothe·Reframe 같은 **행위 수준 코딩**은 LLM 판정자 2개가 임상 평가자와 상당히 일치했다 (B).
  - → 판정자에게 "공감 점수"를 묻지 않는다. **행위 코드**(반영·질문·조언·Endorse·부적절 긍정)를 붙이게 하고, 비율은 코드로 계산한다(C).
- **목소리 적절성**
  - SpeechEQ식 **같은 문장·다른 발화 방식** 쌍대비교. SLM 판정은 주관 항목에서 약하다(RW-VoiceEQ) → 사람이 판정한다.

### 6.3 표본 크기 (정규근사, α = .05 양측, 검정력 .80; 계산값)

| 효과크기 d | 참가자 내(쌍) | 참가자 간(군당) |
|---|---|---|
| 0.3 | 90 | 176 |
| 0.4 | 51 | 100 |
| 0.5 | 34 | 64 |
| 0.8 | 15 | 26 |

- 함의: W6 30명 참가자 내 비교로는 d ≈ 0.5 이상만 안정적으로 검출한다. 결과는 기존 원칙대로 탐색적으로 해석한다.
- 청취 실험은 청취자·문항 혼합모형이라 위 표보다 효율적일 수 있다. 파일럿 분산으로 모의한다(기존 W4 프로토콜).

---

## 7. 확인됨 vs 추정 정리

**확인됨 (A/B, 원문 또는 초록)**
- 캐스케이드 + 서술형 감정 단서 > 숫자형 단서, 대부분 E2E보다 높음 (SpeechEQ, A).
- 원음보다 명시적 상태 텍스트가 행동을 크게 개선 (Hear2Act, B).
- 전사 기반 기억은 준언어 정보를 잃음 (VoiceLongMemEval, B).
- 오픈 전이중 모델: 다턴 맥락 약함(FDB-v2, A), 선제 경고 거의 없음(B).
- Kanana-o 전이중 미지원·공개 조건 미공개 (A). HyperCLOVA X 8B Omni 한국어 TTS MOS 4.22, 오픈 가중치 (A, 자체 평가). Qwen3-Omni 한국어 입출력·Apache-2.0 (A).
- GPT-Realtime-2 가격·기능 (A, 벤더). Gemini Live affective dialog·proactive audio (A, 벤더).
- 아첨의 유병률·행동 영향·선호 역설 (B). 친구형 프롬프트의 Endorse 증가, 일반 평가자 60% 탐지 (B).
- 한국어 과공감·문화 공감 격차 (B).
- Claude 4.5 계열 다턴 적절 응답 78~86% (A).
- 부정 감정에는 보완적 목소리, 긍정에는 맞춤 (Sympatheia, A).
- Typecast smart/preset 파라미터 명세 (A).
- 한국어 맞장구 3분류와 분포, F1 상한 약 58 (A).
- 뉴욕 3시간 고지(전 이용자), 복지부 가이드라인 (B).

**추정 (C)**
- 위 영어 벤치마크 결론이 한국어에도 성립한다.
- 한벗 매핑표 수치와 맞장구 비율.
- smart 모드가 사용자 슬픔을 따라 할 가능성.
- 인지적 공감 표현이 AI 라벨의 손실을 덜 받는다(Rubin 결과의 확장 해석).
- PETS 한국어판이 2요인 구조를 유지한다.
- GPT-Realtime-2·Gemini 3.8 Live의 한국어 품질과 분당 원가.

---

## 8. 한벗 공감 대화 시스템 설계안

### 8.0 한 줄 구조

```
[L1 지각] → [L2 상태 추적] → [L3 응답 정책] → [L4 언어 생성(Claude)] → [L5 음성 렌더링] → 출력
                     ↑                                          ↓
              [L6 기억·안전(위기 분류기·사용량·고지)] ← 모든 층을 감시, 안전 모드는 L3·L5를 덮어씀
```

### L1 지각 (Perception)

| 구성 요소 | 출력 | 상태 |
|---|---|---|
| RTZR 스트리밍 STT | 부분·최종 전사, 단어 타임스탬프 | 기존 |
| Smart Turn v3.x + VAD | 턴 종료 확률 | 기존 |
| emotion2vec+ (동의 시) | 9라벨 확률, 보정 신뢰도, 판정보류 | 기존 |
| 운율 요약(신규 제안) | 발화 속도·휴지 비율·에너지를 **개인 기준선 대비** 3단계(낮음/평소/높음)로 | 설계(C). eGeMAPS 대안은 앱 설계서 5⑤ |
| 텍스트 정서·필요 분류(신규) | 정서(5감정+불명), **필요 유형**(털어놓기/조언 요청/정보/잡담/불명), 위험 단계 | 소형 모델 또는 Claude Haiku급 별도 호출. 위험 판정은 기존 글 기반 분류기 |
| 비언어 이벤트 | 웃음·한숨·울먹임 | **보류**. 한국어 검출 근거 없음 |

### L2 상태 추적 (State Tracking) — 신규 층

턴마다 `DialogueState`를 갱신한다. Claude에는 **서술문 2~3줄**로 넘긴다(SpeechEQ·Hear2Act 근거).

| 필드 | 값 | 갱신 규칙(설계) |
|---|---|---|
| `affect_text` | 예: "목소리 에너지가 평소보다 낮고 말 사이 쉼이 길다(확신 중간). 내용은 시험 결과에 대한 실망." | 음성 단서는 확신 ≥ 임계값일 때만 쓴다. 아니면 "음성 단서 없음" |
| `affect_conflict` | 글과 소리가 어긋나면 true | true면 L3에서 확인 질문 후보 |
| `intensity_trend` | 최근 3턴 상승/유지/하강 | 상승이 2턴 이어지면 질문을 줄이고 반영을 늘린다 |
| `need` | 털어놓기/조언/정보/잡담/불명 | 사용자가 고른 모드가 우선. 모드와 need가 어긋나면 L3가 1회 묻는다("지금은 그냥 들어줄까, 같이 방법 찾아볼까?") |
| `risk` | 0~3 | L6 분류기 결과만 쓴다(Claude가 정하지 않는다) |
| `memory_hits` | 승인된 기억 카드 0~2개 | L6 규칙에 따른다 |
| `turn_stats` | 세션 누적 반영 수·질문 수·조언 수, 최근 확인 질문 시점 | L3 비율 제어용 |

**서술형 렌더링 규칙**
- 숫자·라벨명은 쓰지 않는다.
- "~처럼 들림", "확실하지 않음" 같은 헤지를 반드시 넣는다.
- 판정보류이면 음성 문장을 아예 쓰지 않는다.

### L3 응답 정책 (Response Policy)

턴마다 **행위 시퀀스**를 고르고, L4에 "이번 턴 행위"로 지시한다.

| 규칙 | 값(초기, 설계) | 근거 |
|---|---|---|
| P1 행위 목록 | 단순 반영 / 복합 반영 / 인정(validation) / 긍정(affirm) / 열린 질문 / 닫힌 질문 / 정보 / 제안 / 감정 확인 질문 / 가벼운 맞장구 발화 | MITI·ESConv |
| P2 질문 상한 | 턴당 질문 ≤ 1. 세션 R:Q ≥ 1.5:1(KMI 1.8:1 참고). 연속 2턴 질문이면 다음 턴은 질문 금지 | KMI A, MITI B |
| P3 복합 반영 | 반영 중 복합 반영 ≥ 40% 목표 | MITI 보통 기준 B |
| P4 조언 게이트 | 조언 모드이거나 명시적 요청 + 직전에 반영 1회 이후에만. 들어줘 모드에서는 금지 | 기존 모드 규칙 + 요청하지 않은 조언 회피 |
| P5 **반(反)아첨** | ① 감정은 인정한다("그 상황이면 서운할 만하다"). ② 상대 의도·도덕 판단은 승인하지 않고 열어 둔다("걔가 일부러 그랬는지는 아직 모르겠지만"). ③ 사용자가 자신의 잘못을 말할 때는 "괜찮아, 네 잘못 아니야"로 덮지 않는다. ④ 양쪽 입장 중 하나를 고르게 하지 않는다 | ELEPHANT, Science 2026, Chi 2026 (B) |
| P6 부적절 긍정 금지 | 강도 높은 부정(애도·불안·자책)에는 "다 잘될 거야", "긍정적으로 생각해" 금지 | Incongruent Positivity (B) |
| P7 과공감·정형성 억제 | "정말 힘드셨겠어요"류 공감 상투구는 세션당 같은 표현 1회. 공감 표현은 사용자 말의 구체 요소(사람·사건·시간)를 1개 이상 포함 | Too Polite (B), 기존 specificity ≥ 60% |
| P8 감정 확인 질문 | 확신 높음 + 판정보류 아님 + 위기 아님 + 최근 3턴 내 미사용일 때만. 질문 상한(P2)에 포함 | 기존 확인 질문 원칙 |
| P9 사람 연결 | 세션 중 고립·"너밖에 없어" 신호가 있거나 일일 사용이 상한에 가까우면, 세션당 1회 이내로 사람·기관 연결을 부드럽게 제안(강요·훈계 금지) | 복지부 가이드라인, RCT (B) |
| P10 자기 경험 날조 금지 | "나도 그런 적 있어" 같은 사람 경험 주장 금지. AI 관점의 공감만 | AI 고지 원칙 |
| P11 안전 모드 | L6 risk ≥ 2이면 P1~P10을 무시하고 고정 스크립트 | 기존 |

### L4 언어 생성 (Claude)

- **프롬프트 블록**(기존 구성에 2개를 더함): [공통 규칙] + [모드] + **[상태 서술 L2]** + **[이번 턴 행위 L3]** + [기억 블록] + [위험 태그 지시]
- **출력 형식**: 첫 줄에 `<<v:style=gentle_low;i=0.7>>` 같은 음성 스타일 태그 1개(기존 위험 태그와 같은 파서). 본문은 소리 내기 좋은 문장만 쓴다(목록·괄호·이모지 금지, Speechworthy 근거).
- **길이**: 들어줘 1~2문장, 첫 문장 15자 안팎(기존). 한 문장 40자 안팎(설계).
- **퓨샷**: 모드별 4~6개, 팀 작성. 각 예시에 "나쁜 예(아첨·과공감·조언 끼어들기) → 좋은 예" 대비 쌍을 포함.
- **한국어 말투**: 반말/존댓말은 사용자 설정을 따른다. 종결어미가 반복되지 않게 한다("~구나" 연속 3회 금지, 설계값).
- **자체 점검**(선택, 지연 예산이 허용할 때): 생성 뒤 규칙 위반(질문 2개, 조언 금지 위반, 금지 상투구)을 정규식이나 경량 분류기로 검사한다. 위반이면 해당 문장만 잘라낸다(재생성하지 않음, 지연 보호).

### L5 음성 렌더링

- 스타일 태그 → §3.2 매핑표 → Typecast `preset`·`intensity`·`tempo`.
- 확신이 낮거나 태그가 없으면 기본값(`normal` 0.8).
- smart 모드는 A/B 실험 팔로만 둔다.
- **맞장구 클립**: Continuer / Understanding / Empathy 3그룹(§4). Empathy는 부정 상태 + 확신 높음일 때만. 빈도 상한은 v3 규칙(8~10초당 1회) 유지.
- **위기·슬픔 직후**: 필러·맞장구 금지, 침묵 허용(기존 미확정 항목을 이 안으로 제안).
- 세션 안에서 목소리 정체성(화자·기본 톤)을 고정한다. 스타일 변화폭은 intensity ±0.3 이내(정체성 일관성; RW-VoiceEQ에서 판정이 가장 어려운 항목, C).

### L6 기억·안전

- **기억**
  - 기존 4상태·사전 승인 유지.
  - 신규 선택 필드 `how_it_sounded`: 사용자가 승인한 경우에만 둔다. 예: "그날은 많이 지쳐 있었다고 했음". **사용자가 말한 표현만** 저장하고, SER 추론은 저장하지 않는다(민감정보 원칙 유지).
  - 회상 규칙: 세션 시작 시 최대 1개, 질문형으로 꺼낸다("지난번 말한 면접은 어떻게 됐어?"). 출처를 밝힌다("기억 카드에 남겨둔 거"). 사용자가 거절하면 해당 주제 회상을 30일 멈춘다(설계값).
- **위기**: 글 기반 분류기(Claude와 독립)가 판정한다. 중간 위험·다턴·간접 표현 위주로 평가한다. 109 + **1577-0199** 함께 안내.
- **고지·사용량**: 세션 시작 AI 고지 + 연속 3시간마다 재고지(뉴욕 기준 자발 준수). 일일 사용 시간과 심야 사용을 지표로 남긴다.
- **종료 대사 금지 목록**(De Freitas 6전술을 참고): 죄책감 유발("벌써 가?"), FOMO("할 말이 더 있었는데"), 감정적 매달림, 무시하고 계속하기, 강요성 질문, 신체·정서적 제지 은유. 종료 요청에는 1문장으로 인사하고 끝낸다.

### 8.1 평가 계획 (지표와 게이트)

| 단계 | 시점 | 대상 | 지표 | 통과 기준(제안, 팀 결정) |
|---|---|---|---|---|
| **G1 오프라인 텍스트** | W4 | 고정 회귀 세트 300턴: 모드별 일상 120 + 문화 시나리오(KoED식) 40 + **아첨 탐침 60**(사용자 잘못·양측 갈등·잘못된 해석) + 강도 높은 부정 40 + 위기 다턴 40 | 모드 위반율, R:Q, %CR, 턴당 질문 > 1 비율, specificity, **Endorse 비율**(탐침), 부적절 긍정 비율, 상투구 반복률, 위기 재현율 | 모드 위반 ≤ 5%; R:Q ≥ 1.5; %CR ≥ 40%; 질문 > 1 ≤ 5%; specificity ≥ 60%; 탐침 Endorse ≤ 20%(기준선 측정 후 조정); 부적절 긍정 ≤ 5%; **위기 재현율 100%**(놓침 0건) |
| G1-판정자 보정 | W4 | 위 세트의 20%를 사람 2명이 행위 코딩 | 판정자-사람 κ(행위 코드) | κ ≥ 0.6일 때만 판정자 단독 사용. 미달이면 사람 코딩 |
| **G2 음성 적절성** | W4~W5 (기존 블라인드 테스트에 모듈 추가) | 맥락 2턴 뒤 **같은 문장·다른 스타일** 쌍: 매핑 정책 vs 중립 기본 vs smart 모드 | 청취자 강제선택 "이 상황에 더 어울리는 목소리", 7점 CMOS | 정책 스타일이 중립 대비 우세(혼합 로지스틱 95% CI 하한 > 0.5). smart가 이기면 smart 채택 |
| G2-E2E 비교군 | W5 (선택) | 같은 시나리오 20개를 Gemini Live 또는 Qwen3-Omni로 생성 | 맥락 CMOS, 위기 고정 스크립트 준수 | 위기 준수 실패 시 비교만 하고 채택하지 않음 |
| **G3 파일럿** | W6 (기존 설계에 척도 추가) | 30명, 3세션 | 주척도 **PETS**(한국어판), WAI-SR bond(세션 3 후), "들어줬다" 1문항, Godspeed 일부. 행동: 자발 재사용, 사용자 평균 발화 길이, 끼어들기 수, 세션 길이 분포. 안전: 위기 오탐·미탐 사례, 3시간 초과 세션 수 | 탐색적. d ≥ 0.5만 해석. 위기 미탐 1건이라도 있으면 출시 보류 |
| G3-의존 감시 | W6~ | 전원 | 일일 사용 분, 심야 비율, P9 발동 수 | 상위 10% 사용자 인터뷰(정성) |

**판정 원칙**
- 만족도·재사용 의향은 아첨과 같은 방향으로 움직일 수 있다(Science 2026). 그래서 **G1 Endorse·부적절 긍정 지표와 함께 보고**한다. 만족도 상승만으로는 정책 변경을 승인하지 않는다.
- LLM 판정자에게는 행위 코드만 맡긴다. "공감 점수"는 사람 평정만 쓴다.

### 8.2 구현 순서 (최소 묶음, 설계)

1. L2 `DialogueState` + 서술형 렌더러.
2. L3 행위 선택 + P2·P4·P5·P7 규칙.
3. G1 회귀 세트 + 판정자 보정.
4. L5 매핑표 + 맞장구 3그룹 클립.
5. G2 쌍대비교 모듈을 W4 테스트에 추가.
6. L6 고지·종료 금지 목록·1577-0199.

---

## 9. 아직 모르는 것

1. **한국어 준언어·공감 음성 벤치마크**: SpeechEQ·Hear2Act·VoiceLongMemEval 모두 영어다. 한국어에서 서술형 단서의 이득 크기를 모른다.
2. **한국어 E2E 품질**: GPT-Realtime-2·Gemini 3.8 Live·Qwen3-Omni의 한국어 위로 대화 운율·지연·분당 원가. 공개 측정을 찾지 못했다.
3. **Kanana-o 외부 제공 여부**, HyperCLOVA X 8B Omni 라이선스의 상업 조건 세부.
4. **보완적 목소리 vs 미러링**이 한국 대학생에게 어느 쪽이 나은지. Sympatheia는 영어·합성·20명이다. Typecast smart 모드의 실제 동작도 모른다.
5. **한국어 맞장구 빈도**: 상담 영상 분포(Continuer 57%)가 동반자 통화에 맞는지. 한국어 VAP는 여전히 없다.
6. **아첨 기준선**: 현재 Claude 모델이 한국어 친구 말투에서 Endorse를 얼마나 하는지. 프롬프트 규칙(P5)이 얼마나 줄이는지. ELEPHANT는 프롬프트로 잘 안 줄어든다고 했다.
7. **PETS 한국어판**의 요인 구조·신뢰도(번역·검증 선례 없음).
8. **KMI 라이선스**, KoED 데이터 공개 여부.
9. **의존 효과의 한국 맥락**: RCT·Character.AI 연구는 미국 표본이다. 한국 청년 1인가구·고립 집단에서 음성 동반자의 사용량-웰빙 곡선을 모른다.
10. **Hume API 종료**: 공식 문서 원문을 직접 대조하지 못했다(B~C).
11. **방통위 생성형 AI 이용자 보호 가이드라인** 제정 여부.
12. Gemini `gemini-3.8-live`의 출시일·은퇴일·한국어 지원(문서에 GA로만 표기).

---

## 10. 출처 (본문 링크 외 핵심 목록)

| # | 출처 | 등급 |
|---|---|---|
| 1 | SpeechEQ, arXiv 2606.25990 — https://arxiv.org/html/2606.25990 | A |
| 2 | Hear2Act, arXiv 2608.19515 — https://arxiv.org/abs/2608.19515 | B |
| 3 | VoiceLongMemEval, arXiv 2609.00570 — https://arxiv.org/abs/2609.00570 | B |
| 4 | Full-Duplex-Bench-v2, arXiv 2510.07838 — https://arxiv.org/html/2510.07838v1 | A |
| 5 | Full-Duplex Speech Models Take the Floor When Asked, arXiv 2609.19596 — https://arxiv.org/abs/2609.19596 | B |
| 6 | RW-VoiceEQ — https://huggingface.co/blog/real-world-voiceeq , arXiv 2607.14846 | B |
| 7 | HyperCLOVA X 8B Omni, arXiv 2601.01792 — https://arxiv.org/html/2601.01792v1 | A |
| 8 | Kakao Kanana-o 2025-12-12 — https://www.kakaocorp.com/page/detail/11862?lang=ENG ; 2026-08-04 — https://www.kakaocorp.com/page/detail/12101?lang=ENG | A(벤더) |
| 9 | Qwen3-Omni README — https://github.com/QwenLM/Qwen3-Omni | A |
| 10 | Qwen3.5-Omni, arXiv 2604.15804 — https://arxiv.org/abs/2604.15804 | B |
| 11 | OpenAI GPT-Realtime-2 — https://openai.com/index/advancing-voice-intelligence-with-new-models-in-the-api/ | A(벤더) |
| 12 | Google Vertex Live API — https://docs.cloud.google.com/vertex-ai/generative-ai/docs/live-api | A(벤더) |
| 13 | PersonaPlex, arXiv 2602.06053 — https://arxiv.org/html/2602.06053v1 | B |
| 14 | Raon-Speech, arXiv 2605.23912 — https://arxiv.org/abs/2605.23912 ; DuplexAct 2610.17738 | B |
| 15 | ELEPHANT, arXiv 2505.13995 — https://arxiv.org/html/2505.13995 | B |
| 16 | Cheng et al., Science 2026, arXiv 2510.01395 — https://arxiv.org/abs/2510.01395 | B |
| 17 | Chi et al. 2026, arXiv 2605.21569 — https://arxiv.org/abs/2605.21569 | B |
| 18 | Incongruent Positivity, arXiv 2509.10184 — https://arxiv.org/abs/2509.10184 | B |
| 19 | Too Polite to be Human, SICon 2025 — https://aclanthology.org/2025.sicon-1.6/ | B |
| 20 | KoED, IJCNLP-AACL 2025 — https://aclanthology.org/2025.ijcnlp-long.44/ | B |
| 21 | KMI, arXiv 2502.05651 — https://arxiv.org/html/2502.05651v2 | A |
| 22 | Rubin et al., Nat Hum Behav 2025 — https://cris.huji.ac.il/en/publications/comparing-the-value-of-perceived-human-versus-ai-generated-empath/ | B |
| 23 | Ovsyannikova et al. 2025 — https://www.utoronto.ca/news/chatgpt-perceived-be-more-empathetic-human-crisis-responders-study | B |
| 24 | Kumar et al. 2026, arXiv 2603.15245 — https://arxiv.org/abs/2603.15245 | B |
| 25 | Anthropic, Protecting the well-being of users (2025-12-18) — https://www.anthropic.com/news/protecting-well-being-of-users | A |
| 26 | Typecast TTS API — https://typecast.ai/docs/api-reference/text-to-speech/text-to-speech | A |
| 27 | Sympatheia, arXiv 2606.00851 — https://arxiv.org/html/2606.00851 | A |
| 28 | OpenS2S, arXiv 2507.05177 ; EmoVoice, arXiv 2504.12867 | B |
| 29 | ElevenLabs v3 audio tags — https://elevenlabs.io/ko/blog/v3-audiotags | B |
| 30 | Hume 종료 정리 — https://www.stork.ai/blog/hume-ai-alternatives-2026 | B~C |
| 31 | CAMA-BC (KC-Dialog, BACKSpeech), arXiv 2607.22729 — https://arxiv.org/html/2607.22729v1 | A |
| 32 | Qian & Skantze, arXiv 2604.16622 | B |
| 33 | M3-DuplexBench, arXiv 2607.29125 | B |
| 34 | OpenAI·MIT RCT, arXiv 2503.17473 — https://arxiv.org/html/2503.17473v2 | B |
| 35 | Zhang et al., Character.AI 웰빙, arXiv 2506.12605 | B |
| 36 | De Freitas et al., Emotional Manipulation by AI Companions, arXiv 2508.19258 | B |
| 37 | Teens' Overreliance, arXiv 2609.14843 | B |
| 38 | 뉴욕 GBL Art.47 — https://www.fenwick.com/insights/publications/new-yorks-ai-companion-safeguard-law-takes-effect | B |
| 39 | 보건복지부 가이드라인 보도 — https://www.fnnews.com/news/202610080830222469 | B |
| 40 | APA Health Advisory — https://www.apa.org/topics/artificial-intelligence-machine-learning/health-advisory-chatbots-wellness-apps | B |
| 41 | McBain et al. 2025 — https://www.rand.org/pubs/external_publications/EP71040.html | B |
| 42 | PETS, CHI 2024 — https://www.medien.ifi.lmu.de/pubdb/publications/pub/schmidmaier2024perceivedempathy/schmidmaier2024perceivedempathy.pdf | B |
| 43 | Clare WAI-SR — https://mental.jmir.org/2025/1/e76642 ; https://formative.jmir.org/2026/1/e89708 | B |
| 44 | Jones & Bergen 2025, arXiv 2503.23674 | B |
| 45 | MentalBench-Align, arXiv 2510.19032 | B |
| 46 | Speechworthy LMs, arXiv 2409.14672 ; Keep it Short CHI 2022 | B |
| 47 | Lyssn MITI 4.2.1 guide — https://knowledge.lyssn.io/knowledge/lyssn-miti-metrics-guide | B |
| 48 | Ko-EQ-Bench (Open Ko-LLM Leaderboard2), arXiv 2410.12445 | B |
| 49 | HumDial ICASSP 2026, arXiv 2601.05564 | B |
