---
title: "overview-app-design"
tags: ["app-design", "overview", "mvp", "hanbeot", "hypothesis", "paper-evidence", "meeting-followup", "scopus-2026-11"]
created: 2026-10-25T14:51:55.321Z
updated: 2026-11-07T19:52:40.152Z
sources: ["02_제품/한벗 앱 설계서.md"]
links: ["overview-hanbeot-project.md", "overview-technology.md", "overview-benchmark.md", "overview-research-cycle-1.md", "claim-bench-7-no-therapy-positioning.md", "claim-bench-8-emotion-cue-as-question.md", "topic-tech-mvp-stack.md", "claim-app-8-hypotheses-h1-h5.md", "claim-tech-1-ser-model.md", "claim-tech-3-stt-tts-vendors.md", "claim-tech-4-voice-pipeline-architecture.md", "claim-tech-2-memory-architecture.md", "claim-tech-8-crisis-referral-flow.md", "claim-tech-5-latency-target.md", "topic-app-benchmark-map.md", "topic-app-feature-spec.md", "topic-app-screen-flow.md", "topic-app-architecture.md", "topic-app-impl-audio-stt-turn.md", "topic-app-impl-ser-cues.md", "topic-app-impl-dialogue-tts.md", "topic-app-impl-memory.md", "topic-app-impl-safety-crisis.md", "topic-app-impl-consent-privacy.md", "topic-app-stack-and-forks.md", "topic-app-cost-latency-budget.md", "topic-app-schedule-7weeks.md", "topic-app-risks.md", "topic-app-critic-review-1.md", "claim-app-1-pipecat-orchestrator.md", "claim-app-2-call-screen-gemini-live.md", "claim-app-3-emotion-cue-confirmation-rules.md", "claim-app-4-memory-four-states.md", "claim-app-5-crisis-ops-and-tel109.md", "claim-app-6-consent-and-deletion.md", "claim-app-7-schedule-gates-and-cuts.md", "topic-app-paper-evidence.md", "claim-app-9-ser-evaluation-and-calibration.md", "claim-app-10-crisis-state-machine-and-evaluation.md", "claim-app-11-data-flow-retention-and-deletion.md", "claim-feedback-2-professor-answer-draft-round1.md", "topic-meeting-followup-ser-2026-11.md", "topic-ser-context-personalization.md", "topic-data-korean-emotion-speech-datasets.md", "topic-ser-papers-synthesis.md", "claim-app-12-interruption-backchannel-filler-rules.md", "claim-app-13-tts-blind-test-protocol-w4.md"]
category: architecture
confidence: medium
schemaVersion: 1
---

# overview-app-design

상위: [[overview-hanbeot-project]], [[overview-technology]], [[overview-benchmark]], [[overview-research-cycle-1]]

## 한 장 요약 (설계서 0절, 2차 개정 2026-10-25)
1. **무엇을**: 대학생이 음성으로 고민을 말하면 들어주는 AI 친구. React 웹앱(모바일 브라우저 우선)으로 통화하고, 통화 후 요약과 기억 후보를 사용자가 승인한다.
2. **차별점(가설)**: 음성 감정 단서는 확인 질문으로만 쓴다. 기억은 "내가 말한 것"과 "한벗이 느낀 것"으로 나누고 저장 전 동의를 받는다. 위기 시 109 안내와 안전 모드로 전환한다. 치료가 아닌 경청·동반을 내세운다 ([[claim-bench-7-no-therapy-positioning]], [[claim-bench-8-emotion-cue-as-question]]).
3. **참고 앱**: 통화 화면 Gemini Live, 끼어들기 Gemini·ChatGPT·Character.AI, 기억 편집 Nomi·Replika, 기억 제안 Kindroid, 위기 화면 Wysa, 통화 후 결과 클로바 케어콜.
4. **스택**: React + Pipecat + RTZR STT + Smart Turn v3 + emotion2vec+ base + Claude 스트리밍(위험 태그) + Typecast TTS + Postgres/pgvector ([[topic-tech-mvp-stack]]).
5. **7주 범위**: W1 라이선스·문제 인터뷰, W5까지 P0 완료 + 테스트 시작 게이트 통과 후 W6 사용자 20~30명 테스트, W7 분석·발표.
6. **목표**: TTFA P50 1.0s(Wiki 목표)는 예산 합계 1.4–1.5s로 미달 가능, W2 측정 후 1.5s 조정 여부 결정. 위기 평가 목표는 테스트 세트 성능이지 실제 안전성 보증이 아니다.
7. **최대 미확인**: 문제·지불 의사(H1·H5), emotion2vec 가중치·openSMILE 라이선스, 한국어 SER 성능, 커뮤니티 플러그인 성숙도, 109 연동, 실측 TTFA.
이 문서의 위상은 **설계 가설**이다. W6 테스트와 자체 벤치마크로 반증되면 Wiki 결정과 함께 수정한다. 자체실측은 현재 0건.

## 0.1 핵심 가설 (상세: [[claim-app-8-hypotheses-h1-h5]])
| H | 가설 | 반증 신호(임시) | 반증 시 조치 |
|---|---|---|---|
| H1 문제 | 주 1회 이상 털어놓을 상대·시간이 없고 현재 대안에 불만 | 인터뷰 절반 미만 해당, "챗봇으로 충분" 다수 | 타깃 재정의, 통화 루프 + 안전만 유지 |
| H2 음성 선택 | 텍스트보다 음성을 고르는 사용자 상당수 | 텍스트 선택 과반 | 텍스트 우선 + 음성 보조 |
| H3 감정 단서 가치 | 확인 질문이 이해받음을 높이고 침해감은 낮춤 | ON 이해받음이 OFF 이하, 침해감 30% 이상 | SER·확인 질문 P2 강등 |
| H4 기억 승인 수용 | 승인을 귀찮아하지 않고 가치 있게 봄 | 처리율 50% 미만 | 통화별 저장 ON/OFF로 단순화 |
| H5 결제 | 월 9,900–14,900원 지불 의사, 원가가 이를 안 넘음 | 상한 중앙값 9,900원 미만 | 가격·무료 분 상한 재설계 |
표본 20~30명이므로 탐색적 해석만 한다.

## 기술 결정 재검토 조건
| Wiki 결정 | 재검토 조건 | 조치 |
|---|---|---|
| SER = emotion2vec+ ([[claim-tech-1-ser-model]]) | 라이선스 부정, 4-class UA 0.70 미만, H3 반증 | SenseVoice 교체 또는 SER 제외(P2) |
| STT = RTZR ([[claim-tech-3-stt-tts-vendors]]) | 팀 녹음 CER 8% 초과, 플러그인 연동 W2 실패 | WebSocket 직접 구현 → gpt-4o-mini-transcribe |
| TTS = Typecast | 블라인드 MOS 3.5 미만 | ElevenLabs Flash |
| cascade ([[claim-tech-4-voice-pipeline-architecture]]) | 조정 후에도 P50 1.5s 초과 | 미달 보고, S2S 비교 실험 앞당김 검토 |
| 3블록 메모리 ([[claim-tech-2-memory-architecture]]) | 50문항 정답률 70% 미만 또는 H4 반증 | 1블록 단순화 |
| 위기 2단 분류 ([[claim-tech-8-crisis-referral-flow]]) | 평가 세트 기준 미달 | 외부 테스트 미시작 |

## Wiki와 달라진 4곳
| Wiki 페이지 | Wiki 내용 | 설계서 | 사유 |
|---|---|---|---|
| [[claim-bench-7-no-therapy-positioning]] 검증 방법 | PHQ-9/GAD-7 악화 여부 | 사용 안 함(전문가 검토 전) | 비평 18 |
| [[claim-bench-8-emotion-cue-as-question]] | 확인 일치율 70% | "확인 수용률" 수용성 지표로 재정의 | 비평 11 |
| [[claim-tech-5-latency-target]] | P50 1.0s | 유지, W2 측정 후 1.5s 조정 여부 | 비평 8 |
| [[claim-tech-8-crisis-referral-flow]] | 일일 60분·주 6일 | 임시 운영 기준 표기 | 비평 27 |

## 절별 페이지 목록
- 1절 벤치마크 지도 → [[topic-app-benchmark-map]]
- 2절 MVP 기능 명세 → [[topic-app-feature-spec]]
- 3절 화면 흐름 → [[topic-app-screen-flow]]
- 4절 시스템 아키텍처 → [[topic-app-architecture]]
- 5절 ①②③ → [[topic-app-impl-audio-stt-turn]] / ④⑤ → [[topic-app-impl-ser-cues]] / ⑥⑦⑫ → [[topic-app-impl-dialogue-tts]] / ⑧ → [[topic-app-impl-memory]] / ⑨ → [[topic-app-impl-safety-crisis]] / ⑩⑪ → [[topic-app-impl-consent-privacy]]
- 6절 스택·포크 → [[topic-app-stack-and-forks]]
- 7절 비용·지연 → [[topic-app-cost-latency-budget]]
- 8절 7주 일정 → [[topic-app-schedule-7weeks]]
- 9절 리스크 → [[topic-app-risks]]
- 10절 출처 → 각 페이지의 `src-*` 링크
- 11절 비평 반영 → [[topic-app-critic-review-1]]
- 결정: [[claim-app-1-pipecat-orchestrator]], [[claim-app-2-call-screen-gemini-live]], [[claim-app-3-emotion-cue-confirmation-rules]], [[claim-app-4-memory-four-states]], [[claim-app-5-crisis-ops-and-tel109]], [[claim-app-6-consent-and-deletion]], [[claim-app-7-schedule-gates-and-cuts]], [[claim-app-8-hypotheses-h1-h5]]

## 원천
- 설계서: `02_제품/한벗 앱 설계서.md`
- 노트 2건: `05_리서치/한벗 앱 설계서/ux_benchmark.md`, `05_리서치/한벗 앱 설계서/implementation_refs.md`
- 검증표 2건(GPT-6.1 Sol): `.omc/orchestra/reviews/20261025_225231_verify_ux_benchmark.md`, `.omc/orchestra/reviews/20261025_230134_verify_implementation_refs.md`
- 비평 1건(GPT-6 Astra, 27건): `.omc/orchestra/reviews/20261025_232255_critic_app_design.md`
- 출처 슬러그 매핑: `05_리서치/한벗 앱 설계서/src_slug_map.md`
- 실행 run: 20261025_224701

---

## Update (2026-10-26T05:47:03.646Z)

## 2026-10-26 논문 보강
- 기술별 논문 근거 진입 페이지: [[topic-app-paper-evidence]] (원문 `05_리서치/한벗 기술 논문 근거.md`, P1~P101).
- 설계서에 10.1.1절(논문 목록 P1~P101)과 11.1절이 추가됐다.
- 신규 결정: [[claim-app-9-ser-evaluation-and-calibration]] (SER 평가·보정·W6 비교), [[claim-app-10-crisis-state-machine-and-evaluation]] (위기 등급·상태 전이·평가), [[claim-app-11-data-flow-retention-and-deletion]] (데이터 흐름·종료 조건·삭제 범위).
- 교수님 답변 초안 요지: [[claim-feedback-2-professor-answer-draft-round1]].

---

## Update (2026-11-07T11:40:36.029Z)

## 2026-11-07 회의 후속 조사 반영 (미확정)
- 새 topic 페이지(11/9 회의 결정 전 제안): [[topic-meeting-followup-ser-2026-11]] · [[topic-ser-context-personalization]] · [[topic-data-korean-emotion-speech-datasets]] · [[topic-ser-papers-synthesis]]

---

## Update (2026-11-07T19:52:40.152Z)

## 2026-11-08 문헌 심층 반영
- 추가 결정: [[claim-app-12-interruption-backchannel-filler-rules]] (끼어들기·맞장구·필러·말 끝 규칙, 설계값), [[claim-app-13-tts-blind-test-protocol-w4]] (W4 TTS 블라인드 테스트).

## 구현에서 달라진 점

설계서(`02_제품/한벗 앱 설계서.md`)와 구현·계획이 달라진 곳. 결정과 근거만 적고, 상세는 링크한 문서에 있다.

| 날짜 | 설계서 | 달라진 것 | 근거 |
|---|---|---|---|
| 2026-11-28 | 5④ 확인 질문 "목소리가 좀 가라앉은 것 같은데, 맞아?" + [맞아]/[아니야] 버튼 | **폐기.** 앞선 일에 기댄 열린 초대 + 빠져나갈 길. 목소리 언급은 옵트인만(D11). 맞았는지는 다음 발화로 판단 | `04_아키텍처/감정-공감-파이프라인-설계.md` §4.4, 딥리서치 E §b |
| 2026-11-28 | 5④-2 발화 조건 "점수 ≥ 0.6" | 학습형 결합기 M9 + 목표 기반 문턱(확인 ≤ 10~15%, 적중률 ≥ 45%). 맥락 없으면 확인 금지 | 설계 §4.3~4.4, ADR-0006 |
| 2026-11-29 | 5④-2 "직전 5턴에 확인 질문 없음" | 유지(`ser_min_turn_gap: 5`). 설계 문서의 "3턴"을 5턴으로 맞춤 | 설계 §4.4 |
| 2026-11-29 | 5⑨ 위기 분류 | 코드는 키워드 자리표시자 + Claude 태그뿐 → Claude와 독립된 분류기를 P1에, 위기 세트 200턴 이상 | 마스터 플랜 v1.2 D20, `12_기준/평가-기준.md` G-위기 |
| 2026-11-29 | 기준선 "세션 처음 3턴 평균" | 개인·집단 수축 추정, 말투별. 서비스 저장은 운율 통계만(임베딩 금지), 별도 동의 | 설계 §4.2, D21 |
| 2026-11-29 | 오디오 입력 | 분석용 경로는 자동 음량·잡음 제거를 끔. 응답 지연은 클라이언트 재생 종료 시각 기준 | 설계 §4.1 |

| 2026-11-29 | (설계 문서에 값 없음) M9 구현 때 정한 값 | `mismatch_p_nonneg_min` 0.5 · 높은 음높이 기록 기준 z_F0 ≥ 1.0 · 개인 문턱 한 번에 0.02 × 가중 이동 · 혼합 말투는 존댓말 기준선 · 5턴 안/10턴 상한이면 확인 → 여지, 세션 거절 2회·민감정보 동의 없음·안전 모드면 모두 받아들임 · 긍정+높은 음높이 기록은 M < τ_여지일 때만 · SER 판정보류면 no_ser 세트 · "잠"은 "잠을 못/잠이 안/못 잤" 구로만 · s_u는 약한 정답 20개 이상부터 Fisher z 95% CI | `10_구현/apps/api/app/domain/{mismatch,checkin,baseline,minimizers}.py`, `rules.yaml` `mismatch_*` |
| 2026-12-01 | 실제 통화 경로 | RTZR 스트리밍(세션당 연결 1개, 턴마다 Finalize, 말더듬 필터 끔 = 머뭇거림 보존) → Pipecat 1.15 기본 턴 전략(Silero VAD 시작 + Smart Turn v3 끝, 직접 만든 vad_turn 없음) → 한벗 턴 프로세서. 브라우저는 SmallWebRTC(`POST /sessions/offer`, STUN만), WSL 시험은 `app/voice/run_file.py`. 앱 운율은 parselmouth(실험과 1e-4 일치), 집단 기준은 134 전화 녹음 값(`mismatch_population`, 앱 마이크와 다름). 응답 지연은 서버 BotStoppedSpeaking 기준(클라이언트 재생 끝 통로는 아직). 동의 값은 개발용으로 요청에서 받음. `models` 선택 의존성 없으면 SER·글 감정·위기 분류기가 꺼진 채 동작 | `app/voice/`, `services/rtzr.py`, `domain/prosody_z.py` |
| 2026-11-30 | 한 턴 흐름·말하기 | Pipecat 한 턴(`pipeline/turn.py`, `pipecat_turn.py`): 위기 분류기 → SER·글 감정·M8·M9 → Claude → 목소리 스타일 → Typecast. Claude 머리는 위험 태그 줄 + 목소리 태그 줄 두 줄(순서 무관 파싱). 확인 턴은 gentle_low, SER 확신 < 0.6이면 warm, Claude의 neutral은 warm으로(neutral은 위기 전용). 위기 고정 스크립트는 임시 문구(전문가 검토 전). RTZR STT·전송부·운율 z 추출·끼어들기·TTFA 기록은 아직 | `app/domain/{voice_style,dialogue}.py` |
| 2026-11-30 | 글 감정 M6 | klue(134 정답 전사로 학습)를 서비스에 올림. 서비스 입력은 RTZR 전사라 학습과 어긋남. 대답 위치 = 직전에 한벗이 말함. M8 맥락에 한벗 턴도 넣음(SER 0, 길이는 글자 수 ÷ 6.5) | `services/text_affect.py` |
| 2026-11-30 | M9 값(rules.yaml) | 134 학습값으로 교체: τ_확인 0.229·τ_여지 0.195(성인 fit 확인 7.1%, 확인+여지 15%), 운율 개별 무게(크기는 클수록 부정 — 문헌과 반대 부호), w_vc 0, 평활 끔(1.0), no_ser 세트는 짧은 턴 학습값으로 판정보류 긴 턴에도 씀, bright_vli_max 재조정 필요. v1 detect_mismatch·v1 키 삭제 | `11_실험/ml/mismatch/export_rules.py`, E002 §7 |
| 2026-11-30 | SER·M8 서비스 | `services/ser_lora.py`(Whisper+LoRA, 온도 1.05, torch 없으면 None), `domain/context_model.py`(GRU 순수 함수). Pipecat 프레임 연결 전, 글 감정 M6는 스텁이라 실제 실행에서는 확인 질문이 아직 안 나감 | `domain/affect_turn.py`, `pipeline/processors/affect_judge.py` |
| 2026-11-30 | M9 VLI(문헌 무게) | 134 첫 학습에서 VLI 무게 ≈ 0(−0.13), 목소리 기여는 SER p_ser(무게 1.07)에서 나옴. 적중 45%는 확인 약 2%에서만. 운율 개별 항으로 재학습 예정, 짧은 턴은 "여지"까지만 | `11_실험/기록/E002_M9_불일치판정_첫학습.md` |
| 2026-11-29 | 짧은 턴 단서 | 턴 길이·말끝 늘임의 z는 호출 쪽이 넣는다. 기준선은 운율 7개만 저장하므로 이 두 값의 기준선 저장 방식은 미정 | `domain/mismatch.py` `ShortCues` |

- 제출 완료 산출물(`00_제출/소프트웨어 공학/2차 산출물/`)의 옛 문구는 제출 기록이라 고치지 않는다.
