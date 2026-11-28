# D. 사람 같은 TTS — "위로하는 친구 목소리"를 만드는 법 (2026-11-28)

> 질문(팀장): TTS가 로봇처럼 들리지 않고, 진짜 사람이 위로해 주는 것처럼 들리게 하려면?
> 예: 사용자가 낮은 목소리로 "괜찮아…"라고 하면, 한벗은 밝지도 않고 단조롭지도 않고 어색하지도 않은 따뜻한 목소리로 답해야 한다.
>
> 범위: 기존 노트에 **없는 것만** 쓴다. 이미 있는 근거(Sesame CSM 맥락 효과, Audio Turing Test, MOS 천장, MUSHRA 편향, NVSpeech, 맞장구·필러 규칙, W4 프로토콜, Sympatheia 원칙, Typecast smart 확인)는 링크만 걸고 반복하지 않는다.
> - 기존: `01_전략/한벗 최종 계획 v3.md` §1·§2, `05_리서치/목소리(TTS) 조사/hanbeot_voice_tts.md`, `05_리서치/Scopus 조사/03_tts_humanlike_literature.md`, `05_리서치/오픈소스 음성 조사/humanlike_voice_oss.md`, `B_공감대화_사람같은음성.md` §3·§6, `03_에이전트/prompts/system_v1.md`, `03_에이전트/공감-대화-시스템-설계.md` L5
>
> 등급: **A** = 원문·공식 문서를 직접 읽음 / **B** = 초록·검색 요약·2차 자료 / **C** = 미검증 또는 우리 추론. 벤더 자체 수치는 A여도 "(벤더)"로 표시.

---

## 0. 한 장 요약

1. **"위로하는 목소리"는 "슬픈 목소리"가 아니다.** 둘 다 느리고, 낮고, 작다. 차이는 **음높이의 움직임**이다.
   - 슬픈 말투는 억양이 평평해진다. 다정한(tender) 말투는 억양 움직임이 남아 있다 (A, 배우 낭독 연구).
   - 그래서 Typecast `sad` 프리셋은 위로용으로 쓰면 안 된다. "느리게 + 조금 낮게 + 부드럽게 + **억양은 살리기**"가 목표다.
2. **실제 의사도 나쁜 소식을 전할 때 이렇게 바꾼다.** 말 속도 약 196 → 164 단어/분(약 −16%), 평균 음높이 약 165 → 155Hz(약 −1반음). 이 말투를 청취자가 "더 배려한다"고 평가했다 (A, 의사 12명·청취자 27명, 2011).
3. **느린 속도는 근거가 비교적 일관된다. 음높이는 엇갈린다.** 가상 의료 상담원 실험(2026, 75명)에서 느린 말은 만족도를 높였고, 음높이 변화는 효과가 없었다 (A). → 속도는 확실히 쓰고, 음높이는 "조금만, 실험으로" 정한다.
4. **로봇처럼 들리는 가장 큰 원인은 "문장을 따로따로 읽는 것"이다.** 앞뒤 대화를 모르고 합성하면 억양이 대화와 안 맞는다. 스트리밍에서 뒷말을 못 보면 운율이 더 망가진다. 뒤 2단어만 미리 봐도 대부분 회복된다는 보고가 있다 (B).
5. **Typecast의 함정을 새로 찾았다.** 공식 스키마상 `previous_text`/`next_text`는 **smart 모드에만** 있다 (A).
   - 즉 "앞 대화 맥락 반영(smart)"과 "직접 감정 지정(preset `tonedown` 등)"을 **동시에 못 한다**.
   - 기존 매핑표(preset 기반)를 쓰면 맥락이 빠진다. 이것을 2주 실험의 핵심 비교로 둔다.
6. **"말하듯 따뜻하게, 조금 느리게, 한숨 섞어"를 그대로 받는 엔진(2026-11)**
   - 자연어 + 한숨 태그: **Gemini 3.8 Flash(-Lite) TTS**(`<sigh>` `<breath>` `<short pause>`), **ElevenLabs v4 / v4 Turbo**(`[sigh]`, 자유 서술 태그) (A, 공식 문서). 한국어에서 태그가 잘 먹히는지는 미검증.
   - 자연어만(한숨 미확인): **Qwen3-TTS 1.7B CustomVoice(Sohee)**, VoxCPM2, Kanana-o(2026-03-04 정식 출시 표기, 약관·가격 미확인 — E 노트 4로 정정).
   - 프리셋으로 근사만: Typecast(현행), Azure MAI-Voice-2.1 Haena(`softvoice`, 미리보기), CLOVA Voice.
   - OpenAI `gpt-4o-mini-tts`는 **2027-01-06 종료**라 제외 (A).
7. **목소리 정체성은 "긴 지시문"에서 흔들린다.** Google 공식 문서가 긴 연출 지시(장면·감독 메모)는 목소리 표류(drift)를 자주 일으킨다고 쓴다. 목소리를 먼저 고정하고 스타일 문구는 짧게 쓰라고 권한다 (A).
8. **텍스트가 절반이다.** LLM 답은 "읽기용"이라 소리로 내면 어색하다. EMNLP 2026 논문이 이것을 별도 정렬 문제로 다룬다 (B). 한벗 `system_v1` 규칙에 위로 전용 규칙(첫마디 짧게, 느낌표 금지, 종결어미 변주, 쉼 위치)을 더한다.
9. **설계 제안 요약**
   - 1차 출시: Typecast 유지. 단 **모드 선택 규칙**(확신 높은 부정 → preset, 그 외 → smart+맥락)을 넣는다.
   - 대체(fallback)·도전자: ElevenLabs v4 Turbo(Pipecat 공식, 지연 약 100ms 벤더). 2위 도전자: Gemini 3.8 Flash-Lite TTS.
   - 오픈소스 연구 트랙: Qwen3-TTS 1.7B CustomVoice(Sohee, Apache-2.0).
   - 엔진에 상관없는 `VoiceStyle` 인터페이스 하나 → 엔진별 어댑터가 파라미터·지시문·태그로 바꾼다.
   - 2주 실험: "진짜 친구가 위로하는 것 같은 쪽" 강제 선택 + 맥락 CMOS, 청취자 30명 이상.

---

## 1. 왜 로봇처럼 들리나 — 원인별 근거

> 용어
> - **운율(prosody)**: 말의 높낮이·길이·세기·쉼. "무엇을"이 아니라 "어떻게" 말하는지.
> - **F0(기본 주파수)**: 목소리 높이. Hz로 잰다. 1반음 ≈ 6%.
> - **CMOS**: 두 소리를 비교해 "어느 쪽이 얼마나 나은지" −3~+3으로 매기는 점수.

| 원인 | 들리는 증상 | 근거 | 등급 |
|---|---|---|---|
| 문장을 맥락 없이 따로 합성 | 앞말과 억양이 안 이어짐. 위로 상황인데 안내 방송처럼 들림 | 맥락 없이 한 문장만 들으면 사람과 차이 없음, 대화 맥락을 주면 사람 녹음 선호(Sesame, 기존 노트). 대화 이력 조건화가 표현력·적합성 CMOS를 올린다는 대화형 TTS 연구 다수 | A(기존) / B |
| 단조로운 억양, 어절마다 끊어 읽기, 미세한 쉼 없음 | "글자 읽는 소리" | Audio Turing Test 실패 원인(기존 노트) | A(기존) |
| 상황과 안 맞는 감정 | 슬픈 사람에게 밝은 톤 = 가장 눈에 띄는 실패 | Audio Turing Test, Sympatheia(기존) | A(기존) |
| 스트리밍에서 뒷말을 못 봄 | 문장 끝이 갑자기 올라가거나 끊김, 긴 문장 붕괴 | 뒷말 미리보기(lookahead) 없으면 운율 저하. 5단어 청크·2단어 미리보기로 긴 문장 WER 71.0% → 4.8% ([arXiv 2603.06444](https://arxiv.org/abs/2603.06444)). 1단어 미리보기가 전체 문맥 표현의 88%, 2단어가 94% 회복([S5-TTS 2606.21882](https://arxiv.org/pdf/2606.21882) 인용값) | B |
| 숨소리가 없거나 어색함 | 기계가 숨을 안 쉼. 반대로 어색한 숨은 더 거슬림 | 숨을 넣은 합성이 무음 쉼보다 자연스러움(KTH, [Székely 2020](https://www.speech.kth.se/tts-demos/szekely2020breathing.pdf)). 숨 표시를 넣어 학습한 모델이 더 자연스러움, 단 숨에 주목하게 하면 합성 숨의 부자연스러움이 드러남(40명, [arXiv 2402.00288](https://arxiv.org/abs/2402.00288)) | B |
| 글로 쓴 문장을 그대로 읽음 | 긴 문장, 목록, 괄호, 숫자 → 지치고 부자연 | LLM은 글쓰기에 맞춰져 있어 TTS용으로는 부적합하다는 정렬 연구([Ready to Speak, EMNLP 2026](https://arxiv.org/abs/2609.01246)). 일본어 음성 LLM도 같은 문제([SpokenElyza](https://arxiv.org/html/2603.12565)). 벤더 지침: 짧게, 숫자 풀기, 마크다운 금지([Inworld](https://docs.inworld.ai/tts/best-practices/prompting-for-tts)) | B |
| 긴 연출 지시문 | 같은 캐릭터인데 목소리가 문장마다 달라짐 | Gemini 공식 문서: 이전 모델식 장면·감독 메모 블록이 목소리 표류를 자주 일으킴 → 비권장([Google AI Studio 문서](https://aistudio.google.com/docs/speech-generation?hl=ko)) | A |
| 지나친 표현 | 과장된 감정 = 연기처럼 들림 | 직접 실험은 못 찾음. 사실적인 TTS는 청취자가 50% 미만만 "사람 같다"고 봐서 불쾌한 골짜기 자체를 검증 못 했다는 연구([Ross 2024](https://www.isca-archive.org/speechprosody_2024/ross24_speechprosody.html)) | B / C |

**읽는 법**
- 요즘 엔진은 "한 문장 음질"은 이미 높다. 남은 차이는 **맥락·감정 적합성·타이밍**이다 (기존 결론과 같음).
- 새로 더할 것: **스트리밍 청크 처리**와 **지시문 길이**도 원인이다. 이 둘은 엔진 선택이 아니라 우리 코드에서 고칠 수 있다.

---

## 2. 고치는 기법 — 무엇이 되고, 어느 엔진에서 되나

| 기법 | 쉬운 설명 | 효과 근거 | 되는 엔진(2026-11, 확인된 것) | 등급 |
|---|---|---|---|---|
| ① 대화 맥락 전달 | 앞뒤 문장을 같이 줘서 억양을 맞추게 함 | Sesame(기존). 단 CMOS가 맥락보다 음질에 끌려간다는 경고도 있음([DailyTalk 계열](https://arxiv.org/abs/2207.01063)) | Typecast `previous_text`/`next_text`(각 ≤2,000자, **smart 모드만**). ElevenLabs `previous_text`/`next_text`/`previous_request_ids`(≤3개; v4 지원 여부는 문서에 없음). Gemini TTS는 맥락 필드 없음, "턴마다 한 번 호출" 권장 | A |
| ② 자연어 스타일 지시 | "따뜻하고 조금 느리게"처럼 말로 지시 | Sympatheia가 Qwen3-TTS에 감정별 지시문을 써서 감정 적절성 1위(A, 기존) | Gemini `speech_metadata.style`("speaking slowly" 등). Qwen3-TTS 1.7B CustomVoice·VoiceDesign `instruct`(0.6B는 불가). VoxCPM2 괄호 설명·`--control`. Kanana-o(정식 출시 표기, E 노트 4로 정정). OpenAI `instructions`(종료 예정) | A |
| ③ 감정 프리셋 + 강도 | 정해진 감정 이름 + 세기 숫자 | 기존 매핑표 | Typecast 7종 × 0~2. Azure Haena `softvoice`·`regretful`·`relieved`·`hopeful` 등. CLOVA `emotion` + `emotion-strength` 0~2(일부 화자) | A / B |
| ④ 비언어 태그 | 문장 안에 한숨·숨·쉼을 표시 | 중국어에서 태그 넣은 출력 선호 75~79%(NVSpeech, 기존, 한국어 외삽 금지) | Gemini `<sigh>` `<breath>` `<short pause>` `<long pause>`. ElevenLabs v3/v4 `[sigh]` `[soft chuckle]`, 자유 서술 `[Warm, intimate narration]`. CosyVoice3 `[breath]` `[laughter]`(괄호 형식 문서 엇갈림). Fish S2 자유 서술(상업 별도 라이선스). **Typecast 없음** | A / B |
| ⑤ 속도·쉼 | 느리게, 구절 사이 쉼 | 의사·상담 연구(§3) | Typecast `audio_tempo` 0.5~2.0, `remove_silence_ms` 0~1,000(2026-09), 쉼 구간은 Compose API에만. ElevenLabs: v4에 속도 슬라이더·SSML 없음, 말줄임표(…)로 쉼 | A |
| ⑥ 스트리밍 + 미리보기 | 첫 소리는 빨리, 운율은 뒷말을 보고 | §1 lookahead 연구 | Typecast HTTP 청크 스트리밍(2026-04, WebSocket 없음). 우리 쪽에서 `next_text`에 다음 문장을 넣는 방식으로 근사 | A / B |
| ⑦ 말하기용 텍스트 | 짧은 문장, 숫자 풀기, 종결어미 변주 | §1 Ready to Speak 등 | 엔진 무관(Claude 프롬프트) | B |
| ⑧ 맞장구·필러 클립 | 미리 만든 짧은 소리 | 기존 v3 §1.4·1.5 | 엔진 무관 | 기존 |

**핵심 판단**
- ①과 ③을 동시에 쓰는 것이 이상적이다. Typecast는 둘 중 하나만 된다(A). ElevenLabs는 두 필드가 한 요청에 같이 있다(v4 실제 지원은 미확인, A/C).
- ④ 한숨·숨은 상용 두 곳(Gemini·ElevenLabs)만 공식 지원한다. 한국어 문장에서 태그가 **소리로 읽혀 버리는지**(태그 누출)가 첫 점검 항목이다. CosyVoice3 서드파티 문서도 오타 태그가 단어로 읽힌다고 경고한다 (B).

---

## 3. 위로하는 목소리의 소리 특성

### 3.1 근거 표

| 연구 | 대상 | 무엇이 바뀌었나 | 청취 결과 | 등급 |
|---|---|---|---|---|
| McHenry 등 2011, Support Care Cancer | 종양내과 의료진 12명, 나쁜 소식 vs 평소 말 | 속도 약 196 → 164 단어/분(p=.015), 평균 F0 약 165 → 155Hz(p=.009). 표에서 계산한 값 | 말소리를 알아듣지 못하게 거른 소리로도 "배려한다" 3.42 → 3.66(p=.028), "공감한다" 3.5 → 3.8(p=.067), "유능하다" 4.0 → 4.2(p=.044). 청취자 27명(대학원생) | A ([PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC12969286/)) |
| Fang 등 2026, Digital Health | 가상 의료 상담원 영상, 75명 | 속도 3단계, 음높이 3단계 조작 | 느린 속도가 빠른 속도보다 만족도 높음(H(2)=6.77, p=.034). 음높이는 효과 없음(p=.295). 말소리 조합 → 공감 경로는 유의하지 않음(p=.24) | A ([PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC13157549/)) |
| Quinto 등 2013, Frontiers | 배우 감정 낭독 | 다정함(tenderness): 평균 F0 169Hz(슬픔 174, 기쁨 234), 강도 68.8dB(슬픔과 함께 최저), 길이 최장(= 가장 느림). **음정 간격 변화가 큼**, 길이 대비(nPVI) 최고 | — | A ([Frontiers](https://www.frontiersin.org/articles/10.3389/fpsyg.2013.00184/full)) |
| 상담자 말투 연구, Interspeech 2022 | 심리치료 녹음 | "**일정한 톤과 음량**"일 때 공감 평가 높음. 긴 말을 느리게, 짧은 말을 빠르게 하면 공감 낮음 | 세션 분류 71% | B ([arXiv 2203.13127](https://arxiv.org/abs/2203.13127)) |
| CUEMPATHY, 광둥어 상담 155세션 | 상담자-내담자 운율 맞추기(entrainment) | **음량 맞추기**가 음높이·속도 맞추기보다 공감 평가와 더 관련 | 관찰자와 내담자의 평가 방향이 반대인 경우도 있음 | A ([arXiv 2310.14181](https://arxiv.org/html/2310.14181)) |
| Titze 칼럼(Brown 등 2017 인용) | 목소리 조작 | 억양을 늘리면 "선량함" ↑, 줄이면 ↓. 속도를 높이면 선량함 ↓, 낮추면 유능함 ↓. 따뜻함 = 거칠지 않고 낮은 배음 쪽 에너지, 중간 음량 | — | B ([PDF](https://www.vocology.utah.edu/_resources/documents/can_vocal_kindness_be_quantified_titze.pdf)) |
| 엄마 말과 영아 진정(프리프린트) | 스트레스 뒤 영아 회복 | 평균 음높이가 아니라 **음높이 변화폭**만 영아 부정 정서 감소를 예측 | — | B ([bioRxiv](https://www.biorxiv.org/content/10.1101/2021.07.02.450379.full.pdf)) |
| 슬픈 시 낭독(PLOS ONE) | 낭독 | 슬픔 = 낮은 F0, 낮은 강도, 느린 속도, 낮은 조화성(더 거친 소리) | — | B ([PLOS ONE](https://journals.plos.org/plosone/article?id=10.1371%2Fjournal.pone.0345072)) |
| McAleer·Belin 2014 | "hello" 64개, 320명 | 신뢰감: 남성은 약간 높은 음높이, 여성은 음높이 움직임(억양)이 관련 | — | B ([Glasgow 보도](https://www.gla.ac.uk/news/headline_312691_en.html)) |
| Gobl & Ní Chasaide 2003 | 합성 음질 7종 | 숨 섞인 소리(breathy)·느슨한 소리가 친밀·편안 인상과 관련된다는 것이 통설 | 본문 미확인 | C |

### 3.2 정리: "위로 목소리 목표 프로필 v0"

| 요소 | 목표 | 왜 | 주의 | 등급 |
|---|---|---|---|---|
| 말 속도 | 평소보다 **10~15% 느리게** (Typecast `audio_tempo` 0.88~0.92) | 의사 −16%, 느린 말 = 배려·만족 | 너무 느리면 "유능함" 하락(Titze), 긴 말을 느리게 하면 공감 하락(상담 연구) → **짧은 문장 + 느리게** | A/B |
| 평균 음높이 | 0 ~ **−1반음** | 의사 약 −1반음 | 음높이 효과는 엇갈림(Fang 2026 무효). 합성 후 피치 이동은 소리가 가공된 느낌을 줄 수 있음 → 0과 −1을 실험 | A/C |
| 억양 움직임 | **유지**(평평하게 만들지 않음) | 다정함 > 슬픔, 억양↑ = 선량함↑, 영아 진정은 변화폭이 예측 | `sad` 프리셋·과도한 `tonedown`은 평평해질 위험 | A/B |
| 음량·에너지 | 조금 작게, **일정하게** | 다정함 = 낮은 강도, 상담자 "일정한 톤과 음량" | 너무 작으면 휴대폰 스피커에서 안 들림 → LUFS 고정(기존 −23 LUFS 평가 조건과 별개로 서비스 출력은 실측) | A/B/C |
| 쉼 | 첫마디 뒤, 공감 단어 앞뒤에 짧은 쉼 | 쉼·숨이 자연스러움에 기여 | 너무 잦으면 머뭇거림으로 들림 | B/C |
| 음색 | 숨이 약간 섞인 부드러운 소리 | 통설 | 근거 약함, 엔진이 "whisper"로 과하게 가면 속삭임이 됨 | C |
| 감정 방향 | 사용자 감정을 **따라 하지 않고 받쳐 준다** | Sympatheia(긍정은 맞추고 부정은 보완), 부정 감정 사용자는 메아리보다 "더 똑똑한 응답"을 원함([질적 연구](https://arxiv.org/pdf/2006.13883)) | 한국어 근거 없음 | A(기존)/B |

**한 줄로**: "느리게, 조금 낮게, 조용하고 일정하게, 그러나 억양은 살아 있게." 이것이 "슬픈 목소리"와 "위로하는 목소리"의 차이다 (A·B 근거 + C 종합).

### 3.3 공감형 음성 대화 논문 (2025~2026, 기존 노트에 없는 것)

| 논문 | 하는 일 | 운율 제어 방식 | 한계 | 등급 |
|---|---|---|---|---|
| Sympatheia(기존) | 감정별 Qwen3-TTS 지시문 | 슬픔 "Warm, gentle, reassuring" / 불안 "Soft, soothing, steady" / 화남 "Calm, firm, controlled" / 지침 "Low energy, slow, gentle" / 기쁨 "Cheerful, warm, upbeat" / 중립 "Neutral, clear, friendly" (Table 6). 속도·피치 수치는 없음 | 영어, 청취자 20명 | A ([arXiv 2606.00851](https://arxiv.org/html/2606.00851)) |
| PRISM (2026) | 사용자 말 속도·쉼 비율·에너지·필러·확신도를 읽고 응답·합성 조절 | 확신이 낮거나 쉼이 잦으면 운율 강도를 낮춰 "더 부드럽게", 쉼이 잦으면 구두점 뒤 짧은 쉼 추가, 필요 시 속도·음량 보정 | StyleTTS2, 평가자 3명·100샘플, 사람 평가 수치는 그림에만 | A(일부) ([arXiv 2606.12902](https://arxiv.org/html/2606.12902)) |
| ES4R (2026) | 대화 이력의 에너지 패턴으로 응답 전략·합성 파라미터 조절 | 에너지 기반 | 초록만 | B ([arXiv 2601.16225](https://arxiv.org/html/2601.16225v1)) |
| Empathy Omni (2025) | 감정 인식 + 공감 음성 응답 음성 LLM | CosyVoice2로 만든 20만 발화 학습 | 한국어 없음 | B ([arXiv 2508.18655](https://arxiv.org/html/2508.18655v3)) |

- **PRISM에서 가져올 아이디어**: 사용자가 **머뭇거리면(쉼 많음, 확신 낮음) 한벗도 표현을 줄이고 더 부드럽게**. 감정 라벨이 불확실해도 쓸 수 있는 신호다(말 속도·쉼은 SER보다 측정이 쉽다, C).

---

## 4. 한국어 TTS 옵션 (2026-11 기준)

> "따뜻·느리게·한숨" 열: ◎ 자연어+한숨 태그 공식 지원 / ○ 자연어 지시만 / △ 프리셋·숫자로 근사 / × 불가.

| 엔진 | 한국어 | 스타일 제어 | 맥락 | 스트리밍·첫 소리 | 가격 | 라이선스·상태 | 따뜻·느리게·한숨 | 등급 |
|---|---|---|---|---|---|---|---|---|
| **Typecast ssfm-v31**(현행) | 네이티브 | smart 또는 preset 7종×0~2, tempo, pitch(±12반음), `remove_silence_ms` | `previous_text`/`next_text` **smart에서만** | HTTP 청크(WAV 32kHz 16bit / MP3). TTFB 약 200ms(벤더 블로그) | Lite 월 $15/20만 자(기존) | 상용. Pipecat 플러그인 v31 지원 미확인(v30까지 문서) | △ (tonedown+tempo, 한숨은 클립) | A / B |
| **ElevenLabs v4 Turbo** | 지원 | 자유 서술 오디오 태그 `[sigh]` `[softly, warm]` | `previous_text`/`next_text`/`previous_request_ids` 필드 있음(v4 지원 미확인) | 중앙값 약 100ms(네트워크 제외, 벤더) | 1천 자당 약 $0.04(기존, B) | 상용. v4에 SSML·속도 슬라이더 없음, 태그 준수 "아직 완벽하지 않음" | ◎ (한국어 태그 효과 미검증) | A / B |
| ElevenLabs v3 Conversational | 지원 | 오디오 태그 | 같음 | 약 165ms(벤더) | 같음 | 상용 | ◎ | A |
| **Gemini 3.8 Flash-Lite TTS** | 지원 | `speech_metadata.style` 짧은 자연어 + `<sigh>` `<breath>` `<short pause>` | 맥락 필드 없음. 턴마다 1회 호출 권장 | `stream: true`, PCM 24kHz. 지연 수치 미공개 | 텍스트 입력 100만 토큰 $0.50, 오디오 출력 100만 토큰 $6(2026-12-31까지 프로모션, 이후 변동) | 상용(Google). 2026-09 출시 | ◎ (한국어 태그 효과 미검증) | A / B |
| Gemini 3.8 Flash TTS | 지원 | 같음, 고품질 | 같음 | 같음 | Flash-Lite보다 비쌈(B) | 상용 | ◎ | A |
| OpenAI gpt-4o-mini-tts | 지원(영어 최적화) | `instructions` | 없음 | 청크 스트리밍 | — | **2027-01-06 종료**. 후속 `gpt-realtime-2.1-mini`는 Realtime API 전용(`/v1/audio/speech` 미지원) | ○ → 제외 | A |
| Azure MAI-Voice-2.1(-Flash) | ko-KR-Haena(여)·Junho(남) | SSML `mstts:express-as` style: Haena = angry, confused, determined, embarrassed, excited, happy, hopeful, joyful, neutral, regretful, relieved, sad, **softvoice**, surprised | 없음 | Flash = 저지연(수치 없음) | Azure 요금표 | **공개 미리보기, 운영 비권장**. 음성 복제는 동의 심사 | △ (softvoice + prosody rate) | A |
| Naver CLOVA Voice Premium | 네이티브 | `emotion` + `emotion-strength` 0~2(vara·vmikyung 등 일부 화자) | 없음 | 스트리밍 미확인. 문장당 200자 | 확인 필요 | 상용 | △ | B |
| Kakao Kanana-o | 주 학습 언어 | 자연어 지시(말투·속도·감정·억양·사투리, 복합 지시, "낮은 목소리로" 예시). InstructTTSEval-ko 94.50(GPT-4o-mini-tts 91.10, Gemini 2.5 Flash 95.38) | 미확인 | 스트리밍 전환 후 첫 음성 1.5 → 0.5초(보도) | — | API CBT 2026-02-27~05-27 종료. **정정(11/28, E 노트 4): HF 문서에 2026-03-04 정식 출시 표기**, 가격·약관 미확인 | ○ (사용 불가) | A(벤더) / B |
| Supertone API(Supertonic 3) | 지원 | 화자별 style 파라미터(MCP 문서) | 미확인 | 스트리밍 지원 여부 문서끼리 엇갈림 | Starter는 출처 표기 조건 상업 이용 | 오픈 가중치 OpenRAIL, 저장소 보관 처리(기존) | △? | B |
| **Qwen3-TTS 1.7B CustomVoice** (OSS) | Sohee: "Warm Korean female voice with rich emotion" | 자연어 `instruct`(1.7B CustomVoice·VoiceDesign만) | 없음(README에 언급 없음) | 첫 패킷 97ms(벤더, 단일 동시). vLLM-Omni는 아직 오프라인 추론만 | 자체 GPU | Apache-2.0(기존 검증) | ○ (한숨 태그 미확인) | A / B |
| Fun-CosyVoice3 0.5B (OSS) | 핵심 4개 언어에 포함(B) | `<\|endofprompt\|>` 앞 instruct, `[breath]` `[laughter]` | 없음 | 양방향 스트리밍 150ms(기존) | 자체 GPU | 0.5B Apache-2.0(기존) | ○ + 숨 태그 | B |
| VoxCPM2 2B (OSS) | 30개 언어(한국어 품질 미확인) | 괄호 안 목소리 설명, `--control "warm and gentle"` | "context-aware"를 표방(세부 미확인) | RTF 약 0.3(4090). 1~3회 생성 권장(편차) | 자체 GPU | Apache-2.0 | ○ | B |
| Fish Audio S2 Pro (OSS) | Tier 2 | 단어 단위 자유 서술 `[whisper in small voice]` | — | RTF < 0.5 | — | Research License, **상업은 별도 계약** | ◎ but 상업 불가 | B |
| Higgs Audio v2/v2.5 | 한국어 표기 | 대화·웃음·속삭임 | 다화자 | — | — | v2 "other", v3 비상업 → 별도 계약 필요 | 연구용 | B |
| MeloTTS-KR | 네이티브 | 없음 | 없음 | CPU 실시간 | 무료 | MIT | × (기준선) | 기존 |

출처: [Typecast 스트리밍](https://typecast.ai/docs/api-reference/text-to-speech/streaming-text-to-speech) A, [Typecast 변경 이력](https://typecast.ai/docs/changelog) A, [Typecast 블로그(TTFB)](https://typecast.ai/kr/learn/?p=5007) B, [Typecast Pipecat 연동](https://typecast.ai/docs/integrations/pipecat) B, [ElevenLabs 모델](https://elevenlabs.io/docs/ko/overview/models) A, [ElevenLabs v4](https://elevenlabs.io/docs/overview/capabilities/text-to-speech/eleven-v4) A, [ElevenLabs 모범 사례](https://elevenlabs.io/docs/overview/capabilities/text-to-speech/best-practices) A, [ElevenLabs API](https://elevenlabs.io/docs/api-reference/text-to-speech/convert) A, [Gemini TTS 문서](https://aistudio.google.com/docs/speech-generation?hl=ko) A, [Gemini 3.8 Flash-Lite TTS 모델](https://ai.google.dev/gemini-api/docs/models/gemini-3.8-flash-lite-tts) B, [OpenRouter 가격](https://openrouter.ai/google/gemini-3.8-flash-lite-tts) B, [LiteLLM 공지](https://docs.litellm.ai/blog/gemini_3_8_flash_tts) B, [OpenAI TTS 가이드](https://developers.openai.com/ko-KR/api/docs/guides/text-to-speech) A, [Azure MAI-Voice](https://learn.microsoft.com/azure/ai-services/speech-service/mai-voices) A, [CLOVA Voice Premium](https://api.ncloud-docs.com/docs/ai-naver-clovavoice-ttspremium) B, [Kakao Kanana-o 발표](https://www.kakaocorp.com/page/detail/12101?lang=ENG) A(벤더), [뉴시스 Kanana-o](https://www.newsis.com/view/NISX20260804_0003735244) B, [Supertone API](https://www.supertone.ai/ko/api) B, [Qwen3-TTS README](https://github.com/QwenLM/Qwen3-TTS) A, [CosyVoice3](https://arxiv.org/html/2505.17589v2) B, [VoxCPM2](https://huggingface.co/openbmb/VoxCPM2) B, [Fish S2 Pro](https://huggingface.co/fishaudio/s2-pro) B, [Higgs v3 라이선스](https://huggingface.co/bosonai/higgs-audio-v3-tts-4b) B.

**읽는 법**
- "자연어 + 한숨 + 상용 + 스트리밍 + 한국어"를 모두 갖춘 곳은 **ElevenLabs v4 Turbo**와 **Gemini 3.8 Flash-Lite TTS** 둘뿐이다. 둘 다 한국어 태그 효과는 아무도 공개 검증하지 않았다.
- Typecast는 한국어 네이티브·맥락·스트리밍·현행 연동이 강점이다. 약점은 자연어 지시와 한숨이 없다는 것, 그리고 **맥락과 감정 지정이 둘 중 하나**라는 것.
- Gemini는 맥락 필드가 없다. 대신 스타일을 우리가 정해 넣는 구조라 "사용자 슬픔을 따라 하는" 위험은 작다(C).
- 오픈소스 중 한국어 위로 실험에 바로 쓸 만한 것은 Qwen3-TTS Sohee다. Sympatheia가 같은 엔진·같은 방식(감정별 지시문)으로 결과를 냈다.

---

## 5. 목소리 정체성과 일관성

| 문제 | 근거 | 한벗 규칙 | 등급 |
|---|---|---|---|
| 감정 스타일을 바꾸면 "다른 사람"처럼 들림 | Gemini: 긴 연출 지시 → 표류. 목소리 디자인으로 고정 + 짧거나 빈 스타일 문구 권장 | 스타일 지시는 **10단어 안팎** 고정 문구 5종만 쓴다. 매 턴 새 문장 생성 금지 | A |
| 태그를 무시하거나 과하게 따름 | ElevenLabs: v4 태그 준수 "아직 완벽하지 않음", 학습에 없던 말투는 결과가 최적이 아닐 수 있음. 같은 모델로 이어야 request ID 연결이 잘 됨 | 태그 사전을 5~8개로 제한, 오디오 검수 후 화이트리스트 | A |
| 목소리마다 지원 감정이 다름 | Typecast: 감정 지원은 목소리별(`GET /v3/voices?model=ssfm-v31`) | **위로용 목소리 선택 조건**: `tonedown`·`whisper`·`normal` 지원 + 저강도에서 억양이 살아 있는 목소리 | A |
| 세션 안 흔들림 | 기존 설계: 세션 내 화자 고정, intensity ±0.3 | 유지. 한 세션 = 한 `voice_id` | 기존 |
| 맞춤 목소리(성우·복제) | Typecast 전문 복제 API(2026-08), Azure는 동의 심사 후 복제, Qwen3 3초 복제 | 출시는 기성 목소리. 맞춤 목소리는 성우 계약 후 | A |
| 동의·윤리 | 부정경쟁방지법 타목(널리 알려진 사람의 성명·초상·음성 보호, AI 합성물 적용은 해석 불확실, 후속 입법 추진 보도) | 실존 인물 닮은 목소리 금지. 성우 계약에 용도·기간·**감정 범위(위로·속삭임 포함)**·철회·AI 고지 명시. 떨리는 목소리가 기부를 늘린다는 연구(기존)처럼 감정 음성은 행동을 바꾼다 → 위로 톤으로 결제·연장 유도 금지 | B ([법률신문](https://www.lawtimes.co.kr/news/articleView.html?idxno=229725)) / C |

---

## 6. 위로 음성의 사람다움을 어떻게 재나

> 기존 W4 프로토콜(v3 §2.2)을 그대로 쓰고, **위로 전용 조건**만 더한다.

### 6.1 자극(들려줄 것)

- 한 문항 = **사용자 음성 클립(낮은 목소리 "괜찮아…" 등) → 한벗 응답 음성**.
  - 사용자 음성은 팀원이 동의 후 녹음한다(실제 사용자 음성 사용 금지).
  - 맥락 없이 응답만 들려주면 "위로가 맞는지"를 판단할 수 없다(Sesame 교훈).
- 위로 시나리오 20개: "괜찮아"(말과 목소리 불일치) 5 / 지침·피곤 5 / 자책 4 / 서운함 3 / 불안 3.
- **사람 기준음**: 팀원 또는 성우가 같은 대본을 "친구를 위로하듯" 읽은 녹음. 숨은 기준으로 섞는다.

### 6.2 질문(측정)

| 문항 | 형식 | 용도 |
|---|---|---|
| "어느 쪽이 **진짜 친구가 위로해 주는 것** 같나요?" | 2개 중 강제 선택(A/B, 순서 무작위) | **주지표 1** |
| "앞 대화에 비춰 어느 쪽이 더 적절한가요?" | 7점 CMOS(−3~+3) | **주지표 2** (기존 W4와 같은 형식) |
| 따뜻함 / 과함(연기 같음) / 밝음 | 각 1~5점 | 실패 모드 확인. "과함"과 "밝음"은 낮아야 함 |
| 감정 적절성 | 1~5점 MOS | Sympatheia와 비교 가능 |
| 사람/모르겠음/기계 | 3택(1/0.5/0) | Audio Turing Test 방식 |
| "이 목소리에 계속 털어놓고 싶다" | 1~5점 | 제품 지표(보조) |

### 6.3 표본 크기 (계산값, α=.05 양측, 검정력 .80)

| 강제 선택 승률 | 필요 판정 수(독립 가정) |
|---|---|
| 60% vs 50% | 약 194 |
| 65% vs 50% | 약 85 |
| 70% vs 50% | 약 47 |

- 청취자 30명 × 쌍당 8문항 = 240판정 → 60% 승률을 잡을 수 있는 규모다. 단 같은 사람의 판정은 독립이 아니라 실제 검정력은 더 낮다 → **혼합 로지스틱 모형**(청취자·문항 임의효과)으로 분석하고 파일럿 분산으로 모의한다 (C).
- CMOS 쌍 비교 표본은 B §6.3 표를 따른다(d=0.5면 34명).

---

## 7. 한벗 TTS 설계 제안

### 7.1 엔진 구성

| 역할 | 엔진 | 이유 | 조건 |
|---|---|---|---|
| **1차(출시)** | Typecast ssfm-v31 (또는 Pipecat 플러그인이 v31 미지원이면 v30) | 한국어 네이티브, 맥락 필드, 스트리밍, 현행 연동, 원가 | 모드 선택 규칙(§7.4) 적용 |
| **대체·도전자 1** | ElevenLabs v4 Turbo | Pipecat 공식, 약 100ms(벤더), 태그 + 맥락 필드 | 한국어 태그 누출률 < 2%(설계값), 2주 실험 통과 |
| 도전자 2 | Gemini 3.8 Flash-Lite TTS | 짧은 자연어 스타일 + `<sigh>` `<breath>`, 저가 | Pipecat 지원 확인, 첫 소리 P90 실측 |
| **오픈소스 연구 트랙** | Qwen3-TTS 1.7B CustomVoice (Sohee) | Apache-2.0, 자연어 지시, Sympatheia 재현 가능 | 비용 단계·논문용. 서비스 전환은 동시 부하 지연 확인 후 |
| 제외 | OpenAI gpt-4o-mini-tts(종료), Azure MAI(미리보기), Fish S2·Higgs(상업 라이선스), Kanana-o(약관·가격 확인 전 보류, 정식 출시 표기는 있음) | — | 상태 변하면 재검토 |

### 7.2 Claude 출력을 "말하기용"으로 만들기

기존 `03_에이전트/prompts/system_v1.md` 규칙(짧게, 목록·괄호 금지, 종결어미 반복 금지, 단정 금지)에 **위로 턴 규칙**을 더한다 (전부 설계값, C).

- 첫 문장은 **짧은 받아 주기 한마디**(10자 안팎): "그래, 알겠어." / "응, 그랬구나."
  - 이유 ① 첫 소리가 빨리 나간다. ② 짧은 말은 엔진이 차분하게 읽기 쉽다. ③ 바로 조언·질문으로 들어가지 않는다.
- 한 턴 2문장, 한 문장 25자 안팎. 위로 턴은 일반 턴(40자)보다 짧게.
- **느낌표 금지.** 물음표는 턴당 1개. 의문문이 연달아 오르면 캐묻는 소리가 된다.
- 쉼은 쉼표와 말줄임표 한 번까지. "근데…"처럼 **말 이음 지점**에만. (Typecast 스트리밍에는 쉼 필드가 없으니 구두점으로 낸다. 효과는 엔진별 실측.)
- 종결어미 변주 목록: "-구나 / -겠다 / -지 / -네 / -어 / -거든". 같은 어미 2연속 지양.
- 공감 단어("힘들었겠다")는 **문장 끝**에 둔다. 한국어는 끝에서 억양이 정리돼 강조가 자연스럽다(C).
- 숫자·영어·약어 금지(기존). "괜찮아"를 되받을 때 **반박하지 않는다**("안 괜찮잖아" 금지).
- 출력 첫 줄 태그는 기존 형식 유지: `<<v:style=gentle_low;i=0.7>>`. 태그는 읽지 않고 렌더러로 보낸다.

### 7.3 스타일 인터페이스 — 감지 상태 → 스타일 → 엔진 파라미터

**원칙**
- Claude가 태그를 **제안**하고, 규칙(domain 순수 함수 + `rules.yaml`)이 SER 확신도로 **최종 결정**한다. 확신이 낮으면 Claude 태그를 무시하고 `warm`(따뜻한 중립)으로 내린다.
- 엔진이 바뀌어도 위쪽 코드는 그대로. 엔진별 어댑터만 바꾼다(CLAUDE.md 규약 2와 같음).

```python
@dataclass(frozen=True)
class VoiceStyle:
    key: Literal["gentle_low", "calm", "warm", "bright", "neutral"]
    intensity: float          # 0.5~1.0, 세션 기준 ±0.3 안
    tempo: float              # 0.88~1.05
    pitch_semitone: int       # 0 또는 -1 (실험)
    nonverbal: Literal["none", "soft_breath", "soft_sigh"]
    use_context: bool         # 맥락 필드 사용 여부
```

**상태 → 스타일 (v0, 설계값)**

| 사용자 상태(L2) | SER 확신 | 스타일 key | intensity | tempo | 비언어 |
|---|---|---|---|---|---|
| 불명·보류 | — | `warm` | 0.8 | 1.0 | none |
| 가라앉음·지침 ("괜찮아…" 낮게 포함) | 높음 | `gentle_low` | 0.7 | 0.9 | soft_breath(턴 첫머리 1회) |
| 가라앉음·지침 | 중간 | `warm` | 0.7 | 0.95 | none |
| 불안 | 높음 | `calm` | 0.6 | 0.9 | none |
| 답답함·화남 | 높음 | `calm` | 0.6 | 0.95 | none |
| 밝음·기쁨 | 높음 | `bright` | 0.8~1.0 | 1.0~1.05 | none |
| 위기 | — | 고정 스크립트, `neutral` 0.5, tempo 0.9 | — | — | 금지 |

**스타일 → 엔진별 변환 (v0)**

| key | Typecast | ElevenLabs v4 Turbo | Gemini 3.8 Flash-Lite TTS `speech_metadata.style` | Qwen3-TTS `instruct` |
|---|---|---|---|---|
| `gentle_low` | preset `tonedown` 0.7, tempo 0.9 **또는** smart+맥락(실험 팔) | 문장 앞 `[softly, warm]` | "warm, soft, a little slow, calm; not cheerful" | "친한 친구가 위로하듯 따뜻하고 부드럽게, 평소보다 조금 느리게. 밝지 않게, 슬프지도 않게." |
| `warm` | smart + 맥락(기본) | `[warm]` 또는 태그 없음 | "warm and friendly, natural conversational pace" | "다정하고 자연스러운 대화 말투로." |
| `calm` | preset `normal` 0.6, tempo 0.9~0.95 | `[calm, steady]` | "calm, steady, gentle" | "차분하고 안정된 목소리로, 천천히." |
| `bright` | preset `happy` 또는 `toneup` 0.8~1.0 | `[cheerful, warm]` | "cheerful, warm, upbeat" | "밝고 따뜻하게, 같이 기뻐하듯." |
| `neutral` | preset `normal` 0.5~0.8 | 태그 없음 | 빈 문자열 | 지시 없음 |

- 스타일 문구는 **영어판·한국어판 둘 다** 실험한다(Gemini·ElevenLabs가 한국어 지시를 같은 수준으로 따르는지 미확인, C).
- `soft_breath`/`soft_sigh` 변환: Gemini `<breath>` / ElevenLabs `[exhales softly]` / Typecast·Qwen3는 미리 합성한 숨 클립(없으면 생략).

### 7.4 맥락 전달

- **Typecast 모드 선택 규칙 (신규, 설계값)**
  - 기본(불명·중립·밝음): `emotion_type:"smart"` + `previous_text` = 직전 한벗 문장 1~2개 + 사용자 마지막 발화 전사, `next_text` = 같은 응답의 다음 문장(있으면).
  - 확신 높은 부정(`gentle_low`·`calm`): `emotion_type:"preset"`(맥락 없음). smart가 사용자 슬픔을 **따라 할 위험**(미러링)을 피한다.
  - 2주 실험에서 "smart+맥락" vs "preset" vs "smart인데 `previous_text`에 **한벗 문장만** 넣기(사용자 슬픈 말 제외)" 세 팔을 비교한다. 세 번째 팔은 맥락의 이어짐은 살리고 미러링은 줄이려는 시도다(C).
- `previous_text`는 최대 2,000자지만 **200~400자**만 쓴다(최근 1~2턴). 오래된 맥락은 엉뚱한 감정을 끌어올 수 있다(C).
- ElevenLabs: 같은 턴 안 문장들은 `previous_request_ids`로 잇고, 턴 첫 문장은 `previous_text`에 사용자 발화 전사.
- Gemini: 맥락 필드가 없으니 스타일 문구가 맥락을 대신한다. 턴 단위로 호출하라는 문서 권고를 따르되, 첫 소리 지연 때문에 **첫 문장만 따로** 호출하고 나머지를 묶는 방식을 실측한다.
- 사용자 발화 원문은 TTS 업체에 맥락으로 보내진다 → **개인정보 처리방침·업체 데이터 보존 정책 확인 필요**(CLAUDE.md 규약 6과 충돌 여부, C).

### 7.5 숨·필러·맞장구 정책

| 소리 | 규칙 | 근거 |
|---|---|---|
| 숨(soft_breath) | `gentle_low`일 때 턴 첫머리 1회까지. 엔진이 자연 숨을 지원할 때만. 청취 검수에서 "어색" 판정 시 끔 | 숨 > 무음(B), 어색한 숨은 역효과(B) |
| 한숨(soft_sigh) | **기본 꺼 둠.** 한숨은 한벗 자신의 지침·짜증으로 들릴 수 있다(C). 실험에서 "공감 한숨"이 친구 같음을 올릴 때만 세션당 1회 | 직접 근거 없음 |
| 필러("음…") | 위로 턴에서는 금지, 침묵 허용(기존 설계 유지) | v3 §1.5 |
| 맞장구 | 기존 3그룹·빈도 규칙 유지. Empathy 그룹("아이고")은 `gentle_low` 확신 높음에서만. 클립은 **같은 목소리·같은 스타일로** 미리 합성 | v3 §1.4, B §3 |
| 사용자 머뭇거림 | 사용자 쉼 비율이 높으면 intensity −0.1, 문장 수 −1 | PRISM 아이디어(A 일부), 수치는 설계값 |

### 7.6 스트리밍과 지연 예산

| 단계 | 예산(설계값) | 근거 |
|---|---|---|
| 발화 끝 → VAD 정지 | 200ms | v3 §1.1 |
| 말 끝 판정(Smart Turn) | 13~95ms | 벤더(기존) |
| STT 최종 전사 | 150~300ms | 실측 필요(C) |
| Claude 첫 문장(10자 안팎) 완성 | 400~600ms | 실측 필요(C). 첫 문장을 짧게 하는 이유 |
| TTS 첫 소리 | Typecast 약 200ms / ElevenLabs v4 Turbo 약 100ms(네트워크 제외) | 벤더 |
| 재생 버퍼 | 50~100ms | C |
| **합계** | **약 1.0~1.5초** | P50 ≤ 1.0초, P90 1.5초 목표(v3)와 맞음 |

- 문장 단위로 TTS를 부른다. **첫 문장은 next_text 없이 바로**, 둘째 문장부터는 Claude가 이미 다음 문장을 만들었으면 `next_text`로 넣는다(재생이 생성보다 느리므로 추가 지연 거의 없음, C).
- 위로 턴은 tempo 0.9라 재생 시간이 약 10% 늘어난다. 첫 소리 지연에는 영향 없음.

### 7.7 실제 예시: 사용자가 낮은 목소리로 "괜찮아…"

**① 지각(L1)·상태(L2)**
- 전사: "괜찮아…"
- SER: 낮은 각성, 약한 부정. 말 속도 느림, 끝이 흐려짐. 세 신호가 같은 방향이라 확신 높음(가정).
- 상태 서술(Claude에 들어가는 문장): "말로는 괜찮다고 했지만 목소리는 낮고 느렸다(추정, 확실하지 않음)."
- 정책(L3): 반영 1 + 부드러운 확인 질문 1. 반박·조언 금지.

**② Claude 출력**

```
<<v:style=gentle_low;i=0.7>>
그래, 알겠어.
근데 목소리가 좀 지쳐 들려서… 오늘 많이 힘들었어?
```

- 왜 이 문장인가
  - "그래, 알겠어." = 사용자의 "괜찮아"를 먼저 존중한다(반박 금지). 10자 이하라 첫 소리가 빠르다.
  - "목소리가 좀 지쳐 들려서" = 단정 대신 들린 그대로(표현 기준 §1).
  - 질문 1개, 느낌표 없음, 종결어미 "-어" / "-어?"로 반말 설정 가정.
- 확신이 **낮으면** 규칙이 `warm`으로 내리고 질문 없는 판을 쓴다: "그래, 알겠어. 얘기하고 싶어지면 언제든 말해."

**③ 렌더러가 확신을 확인** → 높음이므로 Claude 태그 `gentle_low` 0.7을 그대로 쓴다. 확신이 중간이었다면 §7.3 표대로 `warm`(smart+맥락, tempo 0.95)으로 내린다.

**④ TTS 요청 (Typecast, preset 팔)**

```json
POST /v1/text-to-speech/stream
{
  "voice_id": "tc_<위로용으로 고른 목소리>",
  "model": "ssfm-v31",
  "language": "kor",
  "text": "그래, 알겠어.",
  "prompt": { "emotion_type": "preset", "emotion_preset": "tonedown", "emotion_intensity": 0.7 },
  "output": { "audio_format": "wav", "audio_tempo": 0.9, "audio_pitch": 0, "target_lufs": -18 }
}
```

- 둘째 문장 "근데 목소리가 좀 지쳐 들려서… 오늘 많이 힘들었어?"도 같은 설정으로 바로 이어 요청한다.
- **smart 팔**에서는 `prompt`를 `{ "emotion_type": "smart", "previous_text": "그래, 알겠어.", "next_text": "" }`로 바꾼다(사용자 발화 제외판).
- `target_lufs` −18은 휴대폰 스피커용 가정값(C). 세 엔진 모두 같은 값으로 맞춘다.

**⑤ TTS 요청 (ElevenLabs v4 Turbo, 도전자)**

```json
POST /v1/text-to-speech/{voice_id}/stream
{
  "model_id": "eleven_v4_turbo",
  "text": "[softly, warm] 그래, 알겠어. [exhales softly] 근데 목소리가 좀 지쳐 들려서… 오늘 많이 힘들었어?",
  "previous_text": "괜찮아…",
  "voice_settings": { "stability": 0.5, "similarity_boost": 0.75 }
}
```

- v4에는 속도 슬라이더가 없다 → 느림은 태그·말줄임표로만 낸다(A).

**⑥ TTS 요청 (Gemini 3.8 Flash-Lite TTS, 도전자)**

```
model: gemini-3.8-flash-lite-tts, stream: true
speech_metadata.style: "warm, soft, a little slow, calm; not cheerful"
text: "<breath> 그래, 알겠어. <short pause> 근데 목소리가 좀 지쳐 들려서… 오늘 많이 힘들었어?"
```

- 필드 위치는 공식 문서 서술 기준이다. 실제 SDK 요청 형식은 구현 때 확인(C).

**⑦ 왜 따뜻하게 들릴 것인가 (가설)**

| 소리 요소 | 이 요청에서 | 근거 |
|---|---|---|
| 속도 | tempo 0.9 = 약 −10% | 의사 −16%·느린 말 만족↑(A) |
| 음높이 | `tonedown` 0.7 = 약간 낮고 차분, 그러나 `sad`가 아님 → 억양 유지 기대 | 다정함은 억양 변화 유지(A), 슬픔은 평평(B) |
| 에너지 | intensity 0.7, LUFS 고정 = 조용하고 일정 | 상담자 "일정한 톤·음량"(B) |
| 쉼 | "그래," 뒤, "들려서…" 뒤 | 쉼·숨 자연스러움(B) |
| 내용 | 받아 주기 → 들린 그대로 → 질문 1개 | 기존 공감 정책 |
| 정체성 | 같은 voice_id, 짧은 고정 스타일 문구 | 표류 방지(A) |

- 이것이 "확실히 따뜻하게 들린다"는 증거는 아니다. **한국어에서 이 조합을 검증한 연구는 없다.** 그래서 아래 2주 실험이 필요하다.

### 7.8 2주 실험 계획 (목소리 고르기)

**목표**: 출시 엔진·목소리·모드 규칙을 정한다. "진짜 친구가 위로하는 것 같은 쪽"이 주지표.

| 날 | 할 일 | 산출물 |
|---|---|---|
| D1 | 위로 시나리오 20개 대본(§6.1), 사용자 음성 팀원 녹음(동의서), 사람 기준음 녹음 | 대본·녹음 40개 |
| D2 | 목소리 후보 고르기: Typecast(감정 지원 목록 조회 후 3개), ElevenLabs 한국어 2개, Gemini 2개, Qwen3 Sohee. 내부 1차 청취로 엔진당 1개 | 후보 4개 |
| D3 | 합성 조건 만들기 (아래 표) | 약 20문항 × 10조건 |
| D4 | 자동 점검: 태그 누출(태그가 단어로 읽힘)률, 오독(ASR CER + 사람 표기), 음량 정규화 | 누출률·오류표 |
| D5 | 지연 실측: 엔진별 실제 스트리밍 30회, 첫 소리 P50/P90, 한국 리전 | 지연표 |
| D6 | 파일럿 청취 3명, 소요 시간·분산 측정 → 문항 수 확정 | 파일럿 보고 |
| D7~D10 | 본 청취 30명 이상(대학생 20+, 팀 외부), 온라인, 헤드폰 확인, 함정 문항, 균형 배치 | 원자료 |
| D11~D12 | 분석: 혼합 로지스틱(강제 선택), 혼합 선형(CMOS), 과함·밝음 실패율 | 결과표 |
| D13 | 결정 회의. 게이트(아래) 적용 | 결정 기록(ADR) |
| D14 | 선택 엔진의 `VoiceStyle` 변환표·클립 재합성, `rules.yaml` 반영 | 설정 v1 |

**합성 조건 (10개)**

| # | 엔진 | 조건 | 보는 것 |
|---|---|---|---|
| 1 | Typecast | preset `normal` 1.0, tempo 1.0 | 현재 기본값(기준) |
| 2 | Typecast | preset `tonedown` 0.7, tempo 0.9 | 위로 프리셋 |
| 3 | Typecast | smart + 사용자 발화 포함 맥락 | 미러링 여부 |
| 4 | Typecast | smart + 한벗 문장만 맥락 | 미러링 회피 시도 |
| 5 | Typecast | preset `sad` 0.7, tempo 0.9 | "슬픈 목소리 ≠ 위로" 확인(대조군) |
| 6 | ElevenLabs v4 Turbo | 태그 없음 | 기본 |
| 7 | ElevenLabs v4 Turbo | `[softly, warm]` + 숨 태그 | 태그 효과 |
| 8 | Gemini 3.8 Flash-Lite TTS | style 문구 + `<breath>` | 자연어 지시 효과 |
| 9 | Qwen3-TTS Sohee | instruct 한국어 지시문 | 오픈소스 상한 |
| 10 | 사람 | 기준 녹음 | 천장 |

- 청취자 1명이 모든 쌍을 듣지 않는다. 주 비교는 **조건 2 대비 3·4·5·7·8·9**와 **1 대비 2**로 묶어 청취자당 20~25분 안에 끝낸다.

**결정 게이트 (임계값은 팀 결정, 제안값)**

| 게이트 | 제안 기준 |
|---|---|
| 주지표 | "친구 같음" 강제 선택에서 기준(조건 2) 대비 승률 95% CI 하한 > 50% |
| 실패 모드 | "과함" 또는 "밝음" 4점 이상 비율 ≤ 10% |
| 오류 | 오독·누락·태그 누출 비율이 기준 이하(비열등) |
| 지연 | 첫 소리 P90이 전체 예산(1.5초)을 넘기지 않음 |
| 운영 | 비용·Pipecat 연동·끼어들기 취소 지원 |

- 도전자가 주지표만 이기고 다른 게이트를 못 넘으면 **출시는 Typecast + 이긴 조건(2·3·4 중)**으로 간다.
- 조건 5(`sad`)가 조건 2를 이기면 §3의 "위로 ≠ 슬픔" 가설이 한국어에서 틀린 것이다 → 매핑표를 고친다.

---

## 8. 아직 모르는 것

1. **한국어 위로 말투의 음향 연구가 없다.** 이번에 찾은 근거는 영어(의사), 광둥어(상담), 배우 낭독이다. 한국어 해요체·반말 위로의 속도·억양 수치는 우리가 처음 잴 가능성이 크다(연구 기회, v3 T1과 연결).
2. **ElevenLabs·Gemini 태그가 한국어 문장에서 먹히는지** 공개 검증이 없다. 태그 누출·무시 비율을 직접 재야 한다.
3. **ElevenLabs v4가 `previous_text`/`next_text`를 실제로 쓰는지** 문서에 없다.
4. **Typecast smart 모드가 사용자 슬픔을 따라 하는지**, preset을 쓰면 맥락 손실이 얼마나 들리는지 모른다.
5. **Gemini 3.8 Flash-Lite TTS의 한국 리전 첫 소리 지연, Pipecat 지원**이 미확인이다. 2027-01 이후 가격도 바뀐다.
6. **tempo 0.9·pitch −1 같은 후처리형 조절이 한국어에서 자연스러운지** 모른다. 엔진 내부 운율 변화와 단순 늘리기는 다르게 들릴 수 있다.
7. **"슬프지 않게, 하지만 낮게"를 엔진이 구분하는지** 모른다. 조건 2 vs 5 비교가 답이다.
8. **청취자 차이**: 성별·나이·반말/존댓말 선호에 따라 "친구 같음"이 다를 수 있다. 맞장구처럼 개인차가 클 가능성(기존 근거).
9. **반복 노출**: 같은 위로 톤을 매일 들으면 질릴 수 있다. 2주 실험으로는 못 본다 → 출시 후 세션 로그로 본다.
10. **윤리**: 더 따뜻한 목소리가 의존을 키우는지, 사용자 발화를 TTS 업체에 맥락으로 보내는 것이 개인정보 정책과 맞는지 확인이 필요하다.
11. **Kanana-o 정식 API, Supertone 스트리밍, CLOVA 스트리밍**은 상태가 바뀌면 다시 본다.
12. 이번 조사에서 PDF 본문을 못 읽어 B로 남긴 것: Titze 칼럼, 상담자 말투(Interspeech 2022), Gobl 2003, DailyTalk CMOS 경고, Ready to Speak 수치.

---

## 9. 출처 (본문 링크 외 기존 노트 인용)

- Sesame CSM: https://www.sesame.com/research/crossing_the_uncanny_valley_of_voice (A, 기존)
- Audio Turing Test: https://arxiv.org/abs/2505.11200 (A, 기존)
- 맥락 TTS: ACL 2025 context-aware TTS leaderboard https://preview.aclanthology.org/acl25-workshop-ingestion/2025.acl-long.911.pdf (B), 발화 vs 대화 학습 비교 https://arxiv.org/html/2505.07202v1 (B)
- LLM이 운율 제안: https://arxiv.org/abs/2305.10321 (B, 적절성 50% vs 31%)
- 스트리밍: VoXtream https://arxiv.org/html/2509.15969v1 (B)
- 감정 미러링: Chalmers 역할 바꾸기 연구 https://research.chalmers.se/publication/551762/file/551762_Fulltext.pdf (B)
- Qwen3-TTS 기술 보고서: https://arxiv.org/html/2601.15621 (B), DashScope instruct realtime(지시 언어 중·영 표기) https://www.alibabacloud.com/help/en/model-studio/qwen3-tts-instruct-flash-realtime (B)
- Fish S2 기술 보고서: https://arxiv.org/html/2603.08823 (B)
