# 한국어 감정 인식 음성 AI 자원 지형 (SER 결과·데이터·기반 모델·표현 TTS·위로 운율), 2025~2026

작성 2026-11-28. 기존 노트 `05_리서치/논문 딥리서치 2026-11/A_SER_모델구축.md`(이하 A노트), `D_사람같은TTS.md`(이하 D노트), `05_리서치/한벗 논문 보강/ser_korean_papers.md`(이하 K노트)에 있는 내용은 반복하지 않는다. **새로 확인한 것과 바로잡을 것만** 적는다.

등급: **A** = 원문(본문·표·공식 문서)을 직접 읽음 / **B** = 초록·검색 요약·2차 자료 / **C** = 미검증 또는 추론.
AI Hub 데이터는 이번 조사에서 어디에도 올리거나 보내지 않았다(웹 검색·공개 페이지 조회만 함).

---

## Q1. 공개된 한국어 SER 결과 (AI Hub 134·감성 대화·복합 영상, KEMDy19/20, K-EmoCon 등)

### Takeaway
2025~26년에 새로 나온 한국어 SER 수치는 거의 모두 **무작위 8:2 분할, 화자 분리 미보고, 가중(weighted) 지표**다. 음성만 쓴 결과는 KEMDy 7감정 정확도 약 52%, AI Hub 감정 데이터 약 56% 수준이다. 화자 독립 + UA 기준으로는 여전히 K노트의 KEMDy19 4감정 UA 66.3%(Hyeon 외 2024)가 가장 엄격한 수치다. 134(71631/71632)에 대한 새 수치, K-EmoCon SER 수치, emotion2vec 한국어 수치는 이번에도 찾지 못했다.

### Cited Findings
**기존 노트에 이미 있음(재확인만)**
- 134 공식 CNN 정확도 91.37%(성인)·80.21%(청소년), Son·Kwon 2024 VGG16 83.5%·73.0%. 둘 다 화자 분리를 보고하지 않았다. 화자 독립 + UA 수치는 없다 — A노트 §1.1(A)
- KEMDy19 4감정 화자 분리 UA 66.3% / WA 68.3%(GAP+SAP, Hyeon 외 2024, KAIST). KEMDy20 텍스트+음성 정확도 87.5%·F1 44.2(Jeong 외 2023, 중립·기쁨이 약 95%) — K노트 ②④(A), [arXiv 2410.12416](https://arxiv.org/html/2410.12416)(B)

**새로 확인**
- **HyFusER (Applied Sciences 2025, 15(3):1053)** — [DOI](https://doi.org/10.3390/app15031053), [PDF](https://pdfs.semanticscholar.org/9bbb/96a7c3f86753455560811579ca91a71d32a2.pdf) (A, 본문 표 직접 확인)
  - 데이터: KEMDy20(19~39세 일반인 80명, 2인 1세션)에 KEMDy19(성우 40명)를 합침. 원래 22,820개 중 **중립이 15,082개(66%)**. 중립을 2,643개로 줄여 총 10,381개 7감정으로 사용.
  - 분할: **8:2 무작위**(세션·화자 분리 언급 없음). 지표는 클래스 크기 가중 평균(사실상 WA 계열). UA는 보고 안 함.
  - 백본: 텍스트 KoELECTRA, 음성 HuBERT, 이중 교차 어텐션 + 평균 앙상블.
  - KEMDy 결과(정확도 / 가중 F1): 음성 CNN 51.85% / .558, 텍스트 LSTM 59.22% / .605, KoHMT 65.62% / .663, **HyFusER 67.83% / .682**.
  - AI Hub "한국어 감정 인식 데이터"(텍스트+음성, 어느 번호인지 본문 미기재) 결과: 음성 CNN 56.38% / .570, 텍스트 LSTM 70.38% / .704, 단일 모달 가중 앙상블 71.52% / .716.
  - 즉 이 AI Hub 데이터에서는 **텍스트만으로 음성보다 14%p 높다**.
- **Yang·Choi·Moon·Kim 2025, 정보처리학회 논문지 14(6):459–467** — 음성·스펙트로그램·텍스트 3도메인 융합. ResNet50 백본이 가장 좋았고 정확도·F1 0.9306. AI Hub "감정 음성"·"감정 분류" 데이터를 인용하지만 분할·화자 분리·클래스 수가 초록에 없다 — [KoreaScience](https://koreascience.kr/article/JAKO202519950404803.page)(B)
- **K-EmoCon**(KAIST, Zenodo): 사회 이슈 2인 토론 16세션, 세션당 약 10분. 오디오·영상·EEG·E4 생체신호. 감정 라벨은 **본인·토론 상대·외부 관찰자 3관점**으로 5초마다 각성·정서가 + 18개 범주. 파일은 **제한 공개**로, 사용자 동의서와 목적을 자세히 적어 신청해야 하며 부실하면 거절될 수 있다 — [Zenodo 3931963](https://zenodo.org/records/3931963)(A). K-EmoCon으로 음성 SER 수치를 보고한 2025~26 논문은 찾지 못했다(B, 검색 결과 없음).
- **emotion2vec 한국어**: 원 논문은 "10개 언어 13개 데이터셋에서 일관된 향상"을 주장하지만 한국어 포함 여부는 확인하지 못했다 — [arXiv 2312.15185](https://arxiv.org/html/2312.15185v1)(B). Emotion2Vec-S는 주로 중국어·영어로 학습됐다 — [arXiv 2502.18186](https://arxiv.org/pdf/2502.18186)(B). MERaLiON-SER는 "모든 데이터셋에서 더 나은 단일 emotion2vec 모델은 없다"고 보고했다 — [arXiv 2511.04914](https://arxiv.org/pdf/2511.04914)(B).
- Whisper 인코더 + KEMDy 조합 논문은 이번에도 없음. Whisper STT 전사 뒤 텍스트 분류를 하면 "감정 표현이 왜곡·단순화된다"는 국내 보고만 있다 — [한국정보기술학회](https://ki-it.com/_common/do.php?a=current&b=21&bidx=4205&aidx=46436)(B)

### Inferences
- 국내 2025 논문들은 모두 **WA·가중 F1 + 무작위 분할** 관행이라, 한벗이 134에서 **짝 단위 화자 독립 분할 + UA/macro-F1**로 낸 수치가 사실상 첫 엄격 기준선이 된다(C, A노트 결론 5와 같은 방향).
- HyFusER의 "AI Hub 데이터에서 텍스트 70% > 음성 56%"는 대본형·상황 제시형 데이터에서 문장 자체에 감정이 실린다는 K노트 ⑥과 같은 신호다. 134처럼 자유대화 + 대화 단위 라벨이면 텍스트 우위가 더 커질 수 있다. 그래서 **"텍스트는 중립인데 음성만 부정"** 하위 집합을 따로 평가해야 숨은 감정 탐지 능력이 보인다(C).
- K-EmoCon의 **외부 관찰자 라벨**은 A노트가 지적한 134의 공백(독립 관찰자 라벨 없음, felt vs perceived 비교 불가)을 메울 수 있는 유일한 한국어 자원이다. 다만 16세션이라 학습용이 아니라 **평가·분석용**이다(C).

### Gaps
- AI Hub "한국인 감정인식을 위한 복합 영상"(263)·"감성 대화 말뭉치"(86) 음성 부분에 대한 **화자 독립 SER 수치**는 찾지 못했다.
- KEMDy20 단독, 세션 분리, UA 기준의 2025~26 수치는 찾지 못했다.
- KCI·DBpia·RISS의 2025~26 석사논문은 검색 엔진에 거의 잡히지 않았다. 원문 DB 직접 검색이 필요하다.
- emotion2vec+ large의 한국어 성능은 공개 수치가 없다. 직접 측정해야 한다.

---

## Q2. 그 밖에 쓸 수 있는 한국어 감정 음성·공감 대화 데이터와 이용 조건

### Takeaway
음성 + 감정은 KEMDy19/20(ETRI)과 K-EmoCon(KAIST)이 핵심이다. 공감 **응답** 쪽은 AI Hub **공감형 대화(71305)**가 가장 직접적이다. 이 데이터는 텍스트만 있지만 응답마다 **위로·격려·동조·조언** 라벨이 붙어 있다. AI Hub 데이터는 대체로 "내국인만 신청", 국외 이용은 별도 합의다. 그래서 원문을 국외 API(Claude 등)로 보내는 일은 피한다.

### Cited Findings
- **AI Hub 공감형 대화 (dataSetSn=71305)** — [AI Hub](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=71305)(A, 페이지 조회)
  - 2022년 구축. 대화 세션 31,821개, 발화 472,055건. **텍스트만**(tsv, json). 음성 없음.
  - 구조: 감정 화자는 주어진 감정·상황대로 말하고, 공감 화자는 공감하며 응답한다. 관계 7종(부모자녀·조손, 부부, 형제·자매, 연인, 직장 동료, 친구, 지인).
  - 시작 감정: 기쁨·당황·분노·불안·상처·슬픔. 후속 감정: 중립·기쁨.
  - **공감 응답 유형: 조언·격려·위로·동조**(중복 태깅).
  - 이용: "내국인만 데이터 신청이 가능". 안심존 신청 시 재직·재학 증빙이 필요하다.
- **AI Hub 감성 대화 말뭉치 (dataSetSn=86)**: 2020년 구축, 오디오+텍스트, 음성 약 1만 문장 + 코퍼스 27만 문장 — [AI Hub](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=86)(B, 검색 요약)
- **AI Hub "감성 및 발화스타일 동시 고려 음성합성 데이터"**: 이름은 AI Hub 연관 목록에서 확인. 번호·규모는 미확인 — [AI Hub 검색](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=86)(B)
- AI Hub "감정 및 발화 스타일별 음성 데이터" 범주에는 전문 성우의 스튜디오 녹음이 있고, SC VALL-E가 한국어 스타일 제어 TTS 학습에 썼다 — [arXiv 2307.10550](https://arxiv.org/pdf/2307.10550)(B)
- **KEMDy19/KEMDy20** 배포처는 ETRI 나눔(`nanum.etri.re.kr/share/kjnoh/KEMDy20`) — [HyFusER 참고문헌](https://pdfs.semanticscholar.org/9bbb/96a7c3f86753455560811579ca91a71d32a2.pdf)(A). 약관 페이지는 이번 조사 중 접속 거부(ECONNREFUSED)로 읽지 못했다. 검색 요약상 나눔 약관은 "데이터 다운로드는 제공자 동의가 있어야 가능"하다 — [ETRI 나눔 약관](https://nanum.etri.re.kr/service?lang=En_us)(B)
- **K-EmoCon**: 제한 공개, 목적 심사. 라이선스 이름은 페이지에 없고 별도 동의서를 따른다 — [Zenodo](https://zenodo.org/records/3931963)(A)
- **국립국어원 모두의 말뭉치**: 2025-07에 AI 학습용 말뭉치 등 10종을 추가 공개했다. 112종은 누구나 온라인 약정서를 쓰고 승인받아 이용한다 — [시대 기사](https://www.sidae.com/article/2025070206228049664)(B). 상업 이용·국외 반출 조항은 확인하지 못했다.
- AI Hub 공통 조건(학습 모델 상용 허용, 원본 재배포 금지, 국외 이용 별도 합의)은 A노트 §2.5(A)에 있다.
- 합성 공감 대화(HF `Smoked-Salmon-s/empathetic_dialogues_ko`)는 GPT-4·GPT-3.5로 만든 데이터다. "공감 표현 → 일반 대화 → 관련 질문" 순서를 따른다 — [HF](https://huggingface.co/datasets/Smoked-Salmon-s/empathetic_dialogues_ko/blob/main/README.md)(B). OpenAI 약관상 경쟁 모델 학습 제한이 있을 수 있다(C).
- KETI 2023 학회 논문은 정서 교감형 시스템 대화 데이터 구조를 제안했다. 사용자 발화 7기본 감정, 시스템 응답 4전략, 공감 응대는 10개 반응 유형으로 나눴다 — [KoreaScience](https://www.koreascience.kr/article/CFKO202306643316130.pdf)(B)

### Inferences
- 공감형 대화 71305는 한벗 **응답 정책**(03_에이전트) 쪽에 바로 쓸 수 있다. 예: "위로 vs 격려 vs 동조 vs 조언" 응답 유형 분류기, 첫마디 유형 분포 통계, 평가용 예시 대화. 다만 Claude API로 원문을 보내 프롬프트 예시로 쓰는 것은 국외 반출 문제로 NIA 확인 전에는 하지 않는다(C, A노트 §2.5 판단과 같음). 로컬 모델(분류기·통계)로만 쓴다.
- "감성 및 발화스타일 동시 고려 음성합성 데이터"는 Qwen3-TTS·Chatterbox 등 오픈 TTS를 위로 말투로 미세조정할 때 유력한 한국어 소스다. 다만 규모·감정 목록·성우 수를 먼저 확인해야 한다(C).
- 회사(법인) 이용과 해외 팀원 접근은 AI Hub·ETRI·KAIST 모두 **신청자 단위 승인**이 원칙이다. 팀원별로 따로 신청하는 규칙을 유지한다(C).

### Gaps
- KEMDy19/20의 상업적 이용 가능 여부, 법인·국외 이용 조건(약관 원문 미확인).
- 감성 대화 말뭉치 86의 음성 화자 수·감정 라벨 체계, 공감형 대화 71305의 기업 이용 조건 세부.
- 국립국어원 말뭉치 중 감정·구어 음성 말뭉치의 이용 약정 세부(상업·국외).
- AI Hub "웰니스 대화 스크립트" 등 상담 데이터의 현재 제공 상태는 조사하지 못했다.

---

## Q3. 한국어·다국어 음성 기반 모델 (2025~2026)

### Takeaway
2025~26년 국내 오디오 LLM(네이버 HyperCLOVA X 8B Omni, 카카오 Kanana-o, SKT A.X K2 ALM)은 **모두 ASR·TTS 수치만 내고, 감정·준언어 평가는 하나도 내지 않았다**. 한국어 KsponSpeech CER은 Kanana-o(6.45/6.99, 벤더) < Qwen3-Omni(8.46/7.91) < A.X K2 ALM(9.00/9.12) < HCX 8B Omni(10.22/10.15) 순이다. HCX Omni의 음성 인코더가 **Whisper-large-v3 초기화 + 동결**이라는 점은 Whisper 인코더가 한국어 음향 표현에 충분하다는 간접 근거다. 다만 감정용으로는 LoRA가 필요하다(A노트).

### Cited Findings
- **HyperCLOVA X 8B Omni (네이버, 2026-01)** — [arXiv 2601.01792](https://arxiv.org/html/2601.01792v1)(A), [CLOVA 블로그](https://clova.ai/en/tech-blog/hyperclova-x-omni-koreas-flagship-ai-on-the-road-to-omnimodality)(B)
  - 연속 인코더: **Whisper-large-v3에서 초기화, 학습 중 동결**. 16kHz, 128-mel, 25Hz 출력, 2층 MLP 어댑터(Qwen2-Audio 설계).
  - 이산 토크나이저: SenseVoice-Large 인코더에 FSQ 삽입, 코드북 6,561개, 초당 25토큰.
  - 음성 출력: Unit-BigVGAN(BigVGAN-v2 기반) + ECAPA-TDNN 화자 임베딩(참조 음성). 토큰당 40ms.
  - 한국어 ASR WER: KsponSpeech-clean 28.74 / other 33.09 / Fleurs-ko 15.33. 비교: Qwen2.5-Omni-7B 34.96/36.76/16.23.
  - 한국어 TTS MOS(청취자 30명, 한국어 10문장): **OMNI 4.22**, Gemini-2.5 Flash 4.20, ElevenLabs v3 4.05, GPT-4o-mini-tts 3.43, Qwen3-Omni 3.40. 영어에서는 OMNI 3.94로 Gemini 4.44보다 낮다.
  - 감정·준언어 평가: **없음**.
  - 라이선스: 상용을 조건부로 허용하는 자체 라이선스(HyperCLOVA X SEED 8B Omni Model License). 조건 원문은 확인하지 못했다.
- **SKT A.X K2 ALM** — [HF 모델 카드](https://huggingface.co/skt/A.X-K2-ALM)(A)
  - 약 22B-A4B. 동결된 A.X K2 Light(20B-A2.7B MoE) 위에 300M chunk-wise Conformer 인코더를 얹었다. 인코더는 라벨 없는 음성 40만 시간으로 자기지도 사전학습(multi-codebook random quantization)했고, 341M 스트리밍 transducer로 미세조정했다.
  - KsponSpeech CER: clean 9.00 / other 9.12. 비교: Qwen3-Omni-30B-A3B 8.46/7.91, Qwen2.5-Omni 18.96/22.72, HCX 8B Omni 10.22/10.15.
  - 카드 본문은 "Qwen3-Omni를 능가"라고 쓰지만 **표에서는 Qwen3-Omni가 더 낮다**(인코더 단독 비교를 말하는 것일 수 있음, 불일치).
  - 라이선스 `h-research`. **가중치는 "공개 예정"**이다.
- **KRAFTON A.X K2 Raon-Speech 21B-A3B**: 한·영 음성 LM, **CC BY-NC 4.0(비상업)** — [HF](https://huggingface.co/KRAFTON/A.X-K2-Raon-Speech-21B-A3B)(B)
- **Kakao Kanana-1.5-o-9.8B-instruct (Kanana-o)** — [HF API 문서](https://huggingface.co/kakaocorp/Kanana-1.5-o-9.8B-instruct-2602-API_Doc)(A, 벤더)
  - 입력 텍스트·이미지·오디오, 출력 텍스트·오디오. **2026-03-04 API "official release"**라고 적혀 있으나, 같은 페이지에 "Beta Community 참여" 안내도 있다.
  - KsponSpeech CER clean 6.45 / other 6.99(괄호 안 18.92/22.72는 설명 없음). KsponTTS CER 2.23.
  - `latency_first` 파라미터(첫 음성 지연 감소, 품질 약간 저하 가능). Kanana License. 감정 수치 없음. 가격 미기재.
  - **D노트 바로잡기**: D노트는 Kanana-o를 "API CBT 종료, 정식 공개 미확인"으로 적었다. HF 문서는 2026-03-04 정식 출시를 표기한다. 다만 가격·약관·실제 가입 가능 여부는 여전히 미확인이다(B).
- 카카오가 2026-07-28 공개한 Kanana-2 소형 4종은 **텍스트 전용**이다 — [서울경제](https://en.sedaily.com/technology/2026/07/28/kakao-open-sources-kanana-2-lightweight-ai-models-with-30)(B)
- **Whisper 한국어**: OpenAI의 공식 turbo Kspon 제로샷 수치는 없다.
  - 커뮤니티 카드에 Whisper-large-v3(원본) Kspon eval_clean CER 17.03%, 한국어 미세조정 turbo 8.68%, Return Zero 5.91~6.18%가 비교로 있다 — [HF 검색 요약](https://huggingface.co/o0dimplz0o/Whisper-Large-v3-turbo-STT-Zeroth-KO-v2)(B, 자가 보고)
  - Zeroth로 미세조정한 turbo는 테스트 CER 7.58% → 2.06%(읽기 음성, 테스트 절반 분할) — [HF ghost613](https://huggingface.co/ghost613/whisper-large-v3-turbo-korean)(A, 자가 보고)
- **emotion2vec 한국어 성능**: 공개 수치 없음(Q1 참고)(B).
- **LG EXAONE 음성 모델**: 2025~26 공개 음성 모델은 찾지 못했다(B, 검색 결과 없음).

### Inferences
- **준언어(감정) 특징 관점의 순위는 아무도 공개 측정하지 않았다.** 국내 오디오 LLM은 모두 의미·전사 중심으로 평가됐다. LISTEN(A노트 §3.1)의 "transcribe rather than listen" 경향을 감안하면, "괜찮아…" 저톤 탐지에 이들 LLM을 그대로 쓰는 것은 근거가 없다(C).
- HCX Omni가 Whisper-large-v3 인코더를 **동결**한 채 한국어 ASR에서 Qwen2.5-Omni보다 낫다. 그러니 Whisper-v3 인코더의 한국어 음향 표현은 쓸 만하다(C). 다만 A노트 근거상 SER은 동결 large-v3가 약하므로(IEMOCAP UAR 0.433) LoRA를 전제한다.
- A.X K2 ALM의 300M Conformer 인코더(40만 시간 자기지도)는 공개되면 **한국어 특화 SSL 인코더**로 SER 백본 후보가 된다. 하지만 `h-research` 라이선스라 상용에는 별도 확인이 필요하다(C).
- Kanana-o API는 한국어 ASR이 가장 좋아 STT 후보가 될 수 있다. 하지만 사용자 음성을 외부 API로 보내는 정책(고지·동의)과 AI Hub 데이터 송신 금지를 지켜야 한다. 평가에는 **자체 녹음만** 쓴다(C).

### Gaps
- NVIDIA Canary/Parakeet 다국어 모델의 한국어 지원 여부는 이번에 확인하지 못했다(기억상 유럽어 중심이라 한국어 미지원으로 보이나 C).
- hubert-base-korean, 한국어 wav2vec2 계열의 2025~26 갱신·SER 수치 없음.
- HCX SEED 8B Omni 라이선스의 구체 조건(사용자 수 상한, 출처 표기 등) 원문 미확인.
- Upstage 음성 모델은 조사하지 못했다.

---

## Q4. 한국어 표현 TTS·음성 변환 (2025~2026)

### Takeaway
D노트 표에 더할 새 사실은 다섯 가지다.
1. Typecast는 2026-10 `ssfm-v31`, 2026-07 **compose(구간별 음성 설정) API**가 나왔지만, smart(맥락)와 preset(감정 지정)은 여전히 별개 `emotion_type`이다.
2. **Chatterbox Multilingual V3**가 한국어·MIT·감정 강도 조절을 지원하는 오픈소스 대안이다.
3. **HyperCLOVA X 8B Omni**는 한국어 TTS MOS 4.22로 Gemini-2.5 Flash와 같은 수준이다. 조건부 상용 허용 오픈 가중치다.
4. **Kanana-o**는 한국어 스타일 지시 TTS를 API로 제공한다(정식 출시 표기, 조건 미확인).
5. Qwen3-TTS 공식 미세조정은 **단일 화자 전체 파라미터 SFT**다. 16GB에서는 0.6B 또는 서드파티 LoRA 경로가 현실적이다.

### Cited Findings
- **Typecast 변경 이력** — [Typecast changelog](https://typecast.ai/docs/ko/changelog.md)(A)
  - 2026-10-28 `ssfm-v31`: 입력 텍스트 충실도(발화 안정성) 개선.
  - 2026-09-15 `remove_silence_ms`(0~1000ms).
  - 2026-08 Premium(professional) 클로닝.
  - 2026-07 `GET /v1/voices/recommendations`(자연어 설명으로 목소리 추천), **`POST /v1/text-to-speech/compose`(구간별 음성 설정 다중 구간 합성)**.
  - 2026-04 `with-timestamps`, `stream`.
  - 2026-01 `ssfm-v30`: smart(`previous_text`/`next_text`) vs preset(`whisper`·`toneup`·`tonedown` 포함 7종, intensity). 37개 언어.
  - 두 모드를 섞는 방법은 문서에 없다. WebSocket과 v40은 없다.
- **Chatterbox Multilingual V3 (Resemble AI)** — [Resemble](https://www.resemble.ai/learn/models/chatterbox-multilingual)(A), [Resemble 공지](https://www.resemble.ai/resources/chatterbox-multilingual-v3-tts-with-embedded-watermarking-for-25-languages)(B)
  - 한국어 포함 20개 이상 언어. **MIT 라이선스**, HF 가중치 공개, 자체 호스팅 가능.
  - "생성마다 감정과 강도 조절". 워터마크 내장(제목 표기).
  - 한국어는 코드에서 한글을 자모로 분해(`korean_normalize`)한 뒤 토큰화한다 — [검색 요약](https://github.com/travisvn/chatterbox-multilingual)(B).
  - NVIDIA 호스팅판은 NVIDIA Open Model Agreement를 따른다 — [NVIDIA 카드](https://build.nvidia.com/resembleai/chatterbox-multilingual-tts/modelcard)(B).
  - 지연·모델 크기는 페이지에 없다.
- **HyperCLOVA X 8B Omni TTS**: 한국어 MOS 4.22(±0.11). 참조 음성 화자 임베딩(ECAPA)으로 목소리를 지정한다. 스타일·감정 지시 기능과 스트리밍 지연은 보고서에 없다 — [arXiv 2601.01792](https://arxiv.org/html/2601.01792v1)(A)
- **Kanana-o TTS**: 스타일 지시 TTS 예시와 프리셋 화자 2종(`preset_spk_1`, `preset_spk_2`), `latency_first`. KsponTTS CER 2.23. 감정 지표 없음 — [HF](https://huggingface.co/kakaocorp/Kanana-1.5-o-9.8B-instruct-2602-API_Doc)(A, 벤더). (D노트의 InstructTTSEval-ko 94.50, 보도된 첫 음성 0.5초는 그대로 유효.)
- **Qwen3-TTS 미세조정**
  - 공식 경로: Base 1.7B/0.6B **단일 화자 전체 파라미터 SFT**. 먼저 Qwen3-TTS-Tokenizer로 오디오를 코드화한다. 예시 batch 2, lr 2e-5, 3 epoch. **다화자 미지원** — [Qwen3-TTS 미세조정 문서(미러)](https://mintlify.com/QwenLM/Qwen3-TTS/advanced/fine-tuning)(B)
  - 서드파티 원커맨드 저장소는 CUDA 12.x, **약 16GB VRAM**, 5~30초 클립 10~100개를 권장한다 — [GitHub sruckh](https://github.com/sruckh/Qwen3-TTS-finetune)(B)
  - LoRA(r=32, α=64) 예시는 서드파티 VoiceDesign 기반뿐이다 — [HF seal-trainer](https://huggingface.co/shiningstar1128/seal-trainer-v01)(B)
  - Baseten은 1.5시간 오디오로 미세조정해도 유사도·품질이 제로샷보다 뚜렷하게 낫지 않았다고 보고했다 — [Baseten](https://www.baseten.co/blog/fine-tuning-qwen3-tts-for-high-quality-voice-cloning/)(B)
  - 기술 보고서: [arXiv 2601.15621](https://arxiv.org/pdf/2601.15621)(미열람)
- **Supertone**: Supertonic 3(2026-05-22) 31개 언어, 경량·속도 중심. Supertone API에서 쓸 수 있다. 감정 파라미터·스트리밍 지연 공식 문서는 못 찾았다 — [Supertone](https://www.supertone.ai/en/work/faster-and-more-accurate-across-31-languages----introducing-supertonic-3)(B)
- 국내 학술: 표현적 음성 변환(운율·감정 일관성 강화) 논문이 음성과학 2025에 실렸다 — [KoreaScience](https://koreascience.kr/article/JAKO202522061205176.page)(B, 내용 미열람). 고령 화자 음성 데이터로 한국어 TTS를 미세조정한 KCI 논문도 있다 — [KCI](https://journal.kci.go.kr/kiots/archive/articlePdf?artiId=ART003306276)(B, 미열람).

### Inferences
- Typecast compose는 "구간별 음성 설정"이다. 첫 구간은 preset `tonedown`, 이후 구간은 다른 설정으로 섞는 식의 **턴 내부 혼합**이 될 수 있다. 하지만 맥락(`previous_text`)은 smart 전용이라, D노트의 "맥락 vs 감정 지정 양자택일" 문제는 **해결되지 않는다**(C, compose 스키마 직접 확인 필요).
- 오픈소스 상용 후보는 이렇게 정리된다(C).
  - **Qwen3-TTS**(Apache-2.0, 자연어 instruct, 첫 패킷 97ms 벤더)
  - **Chatterbox Multilingual V3**(MIT, 감정 강도, 한국어 품질 미검증)
  - **HCX 8B Omni**(조건부 상용, 한국어 MOS 최고 수준이지만 8B LLM 전체를 돌려야 해 16GB에서는 양자화가 필요하고 TTS만 떼어 쓰기 어려움)
- 16GB 미세조정 현실성(C): Qwen3-TTS 0.6B 전체 SFT는 가능성이 높다. 1.7B 전체 SFT는 빠듯하다(LoRA·gradient checkpointing 필요). Chatterbox(0.5B급으로 알려짐, 미확인)는 가능성이 높다. HCX 8B Omni는 불가에 가깝다.
- "세밀한 감정·스타일 + 맥락 + 300ms 이하 스트리밍 + 상용"을 모두 만족하는 **오픈소스는 아직 없다**(C). 맥락 입력을 공식 지원하는 오픈 TTS를 이번에 찾지 못했다.

### Gaps
- Zonos, VibeVoice, Dia, F5-TTS 한국어, Fun-CosyVoice3 한국어, Fish/OpenAudio, Higgs, MeloTTS-KR의 2026 갱신 상태와 한국어 품질: 이번 검색으로는 확인하지 못했다(D노트 표 값 유지). Dia는 영어 전용으로 알려져 있으나 C.
- Naver CLOVA Dubbing, KT·SKT 상용 감정 TTS API의 2026 상태: 검색 결과 없음.
- Chatterbox V3 한국어 MOS·지연, HCX Omni TTS의 스트리밍 지연·스타일 지시 지원 여부.
- ElevenLabs·Gemini의 한국어 태그 효과(D노트 Gap 그대로).

---

## Q5. 한국어 위로·공감 운율 (종결어미 -지·-네·-구나, 맞장구)

### Takeaway
"위로·공감 억양"을 직접 음향 측정한 한국어 연구는 찾지 못했다. 가장 쓸 만한 근거는 세 가지다.
- 응답의 **고조(H%) 경계성조가 비동의·유대 단절·체면 위협으로 읽히고, 저조(L%)는 그 부정적 기능을 줄인다**(Woo 2021, 안병섭 2023 리뷰 인용).
- **복합 경계성조는 주로 화자의 정서적 태도를 실어 나른다**(Park, Jeon 외 2024 인용).
- 담화표지(네/예, 그래, 글쎄, 좀, 뭐)는 같은 형태라도 기능에 따라 경계 위치·경계성조·마지막 음절 길이가 달라진다(송인성 2013~2020).

### Cited Findings
- **안병섭(2023), 「한국어 억양 연구의 성과와 전망」, 한국학연구 85, pp.59–88** — [PDF](https://sejongurimal.korea.ac.kr/bbs/korstudy/269/161434/download.do)(A, 본문 직접 읽음)
  - 이호영(1996)과 Jun(2000)이 종결 억양의 담화 기능을 정리하며 "화자의 감정과 발화 태도와 같은 준언어적 의미"까지 해석했다.
  - 안병섭(2008): 경계성조 고조(H%)는 청자의 직접 반응을 요구하는 기능일 수 있다.
  - **Woo(2021)**: '-거든' 응답에서 고조 경계성조는 청자에 대한 비동의, 유대 관계 단절, 위협 행위 등 유표적 의미로 읽힌다. 저조 경계성조는 이 부정적 기능이 축소된다.
  - 조민하(2011~2019): 억양을 본질적·맥락적 기능으로 나눴다. 반말체 어말어미, '-잖아', 인식 양태 어미 연구가 있다.
  - 송인성(2013~2020): '뭐', '좀', '정말/진짜', **'네/예'(한국어학 81, 2018)**, '글쎄'(한말연구 52, 2019), **감탄사 '그래'**(우리어문연구). 같은 담화표지도 기능이 다르면 억양 경계 위치, 억양구 경계성조 유형, 억양구 마지막 음절 지속시간이 달리 실현된다.
  - 관련: 이소율(2022) 「한국어 종결어미 '-지'의 억양 실현 양상」(현대문법연구 116), 이서배(2018) 「한국어 감정 음성에서 모델로 추출한 피치 곡선 연구」(언어과학 25-3), 이수연·오재혁·정현주(2016) 감정단어 억양 멜로디(인간행동과 음악연구 13-2).
  - 리뷰 자체의 한계 지적: 억양의 의미 기능 연구는 "객관적인 방법론이 미흡"하다. 해석이 운율이 아니라 발화 전체 의미에 기댔을 여지가 있다.
- **Jeon·Kaland·Grice(2024), "A cluster analysis of Korean IP-final intonation", Speech Prosody 2024** — [PDF](https://knowledge.lancashire.ac.uk/52148/1/52148%20Jeon%20et%20al.%20VOR.pdf), doi 10.21437/SpeechProsody.2024-207(A)
  - K-ToBI의 L/H 2단계로는 부족하다. Mid·Top을 더한 4단계가 일부 음성합성에서도 쓰인다.
  - Oh & Kim은 자유발화 4,853문장으로 합성용 목록을 만들었다. L%(평탄·완만 하강)는 확신·자신감, LL%(급하강)는 태도 전달이 필요 없을 때(독백, 명사구 낭독) 나타난다.
  - Lee는 친근·짜증·놀람 등 태도를 실은 낭독을 분석했다.
  - Park: 문장 끝 경계성조는 정서적·구조적 기능, **복합 경계성조는 주로 정서적 태도**를 투사한다.
  - "의미와 경계성조의 대응은 단순하지 않고 조사·어미의 영향을 함께 봐야 한다."
  - 데이터: AI Hub 방언 말뭉치(충청, 20대 3쌍).
- Jeon(2014): 영어권 학습자는 한국어 운율을 "칭얼거림(child-whining)"처럼 듣는다. 잦은 복합 경계성조와 큰 구말 장음화 때문으로 보인다 — [PDF](https://clok.uclan.ac.uk/10620/1/Jeon2014_SP7.pdf)(B, 검색 요약)
- '-네'(mirative) 해석은 운율·담화로 결정된다 — [Yun·Lee 2022](https://linguistics.stonybrook.edu/jiwonyun/publication/2022_Yun_Lee_KL.pdf)(B, 검색 요약)
- 전화 대화 맞장구는 휴지·억양·어조로 삽입 지점을 분류한다. 한국어 모어 화자 발화 간격 평균 0.72초 인용 — [김성환](http://emunhak.com/chart/81_02_kimsh.pdf)(B)

### Inferences
- 한벗 위로 첫마디("그랬구나…", "많이 힘들었겠다", "응…")는 **저조·완만 하강(L%) 끝맺음**을 기본으로 한다. 상승(H%)은 질문으로 확인할 때만 쓴다. 고조 응답은 비동의·거리감으로 읽힐 위험이 있다(C, Woo 2021 기반 추론).
- 복합 경계성조(LHL% 등)는 정서를 실어 따뜻함을 줄 수도 있지만, 과하면 "칭얼거림"·과장으로 들린다. TTS 평가 때 **문말 억양 유형을 별도 체크 항목**으로 둔다(C).
- '네/예'·'그래'·'응'은 기능(동의·맞장구·위로)에 따라 길이·성조가 다르다. 그러니 맞장구 클립은 **기능별로 따로 녹음·선택**해야 한다. 같은 "응" 하나로 돌려쓰면 어색하다(C, 송인성 연구 기반).
- SER 쪽 함의: 134 같은 자유대화에서 문말 경계성조·마지막 음절 길이는 태도 정보가 실리는 자리다. **발화 끝 0.5~1초 운율 특징**(F0 기울기, 장음화)을 보조 특징으로 넣어 볼 가치가 있다(C. A노트의 F0 양자화 +0.010과 연결).

### Gaps
- 위로·공감 발화(예: "-구나", "-겠다", "아이고")의 F0·속도·경계성조를 직접 측정한 한국어 연구: 찾지 못함.
- '-지'(이소율 2022), '네/예'(송인성 2018), '그래' 논문 원문의 구체 수치는 읽지 못했다(리뷰 인용만).
- 한국어 공감 억양 청취 실험(어떤 억양이 "더 위로가 된다"고 평가되는가)은 찾지 못했다. 한벗 2주 TTS 실험(D노트 §7.8)이 사실상 첫 데이터가 된다.

---

## Q6. 실무 권고 (백본·TTS·데이터 신청)

### Takeaway
백본은 기존 계획(Whisper-large-v3 인코더 + LoRA 1순위)을 유지한다. 한국어 근거가 없는 emotion2vec+는 **첫날 동결 특징 선형 프로브 기준선**으로 낮춘다. TTS는 D노트 3강(Typecast·ElevenLabs v4 Turbo·Gemini Flash-Lite)에 **Kanana-o(API)**와 **Chatterbox Multilingual V3(MIT)**를 후보로 더한다. 데이터는 **KEMDy19/20, K-EmoCon(관찰자 라벨 평가용), AI Hub 공감형 대화 71305, 감성 및 발화스타일 음성합성 데이터**를 신청한다.

### Cited Findings (근거 묶음)
- 국내 대형 모델이 Whisper-large-v3 인코더를 한국어 음성 이해에 동결해 쓴다 — [arXiv 2601.01792](https://arxiv.org/html/2601.01792v1)(A)
- Whisper + LoRA가 동결 대비 크게 낫다(IEMOCAP UAR 0.433 → 0.767, large-v3) — A노트 §3.1(A)
- 국내 오디오 LLM은 감정 평가가 없다 — [A.X K2 ALM](https://huggingface.co/skt/A.X-K2-ALM), [Kanana-o](https://huggingface.co/kakaocorp/Kanana-1.5-o-9.8B-instruct-2602-API_Doc), [HCX Omni](https://arxiv.org/html/2601.01792v1)(A)
- emotion2vec 한국어 수치가 없고, 데이터셋마다 최적 변형이 다르다 — [arXiv 2511.04914](https://arxiv.org/pdf/2511.04914)(B)
- 한국어 자유대화 계열에서는 텍스트가 음성보다 강하다(AI Hub 70.4% vs 56.4%) — [HyFusER](https://pdfs.semanticscholar.org/9bbb/96a7c3f86753455560811579ca91a71d32a2.pdf)(A)
- Chatterbox V3 MIT·한국어 — [Resemble](https://www.resemble.ai/learn/models/chatterbox-multilingual)(A). Kanana-o 정식 출시 표기 — [HF](https://huggingface.co/kakaocorp/Kanana-1.5-o-9.8B-instruct-2602-API_Doc)(A). HCX Omni 한국어 TTS MOS 4.22 — [arXiv](https://arxiv.org/html/2601.01792v1)(A)
- 공감형 대화 71305의 위로·격려·동조·조언 라벨, 텍스트 전용, 내국인만 — [AI Hub](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=71305)(A)
- K-EmoCon 본인·상대·관찰자 3관점 라벨 — [Zenodo](https://zenodo.org/records/3931963)(A)

### Inferences (권고안, 모두 C)
**1. SER 백본 실행 순서(134, 짝 단위 화자 독립 분할, UA/macro-F1)**
1. 0일차: emotion2vec+ large·hubert-base-korean **동결 특징 + 선형/작은 MLP**. 몇 시간 안에 하한선을 잡는다.
2. 1순위: **Whisper-large-v3 인코더 + LoRA r=32**(A노트 레시피). 16GB에서 bf16 + gradient checkpointing + 최대 10초 구간으로 돌린다.
3. 2순위: WavLM-L 미세조정. 영어 사전학습이라 한국어 손해 여부를 같이 본다.
4. 보류: A.X K2 ALM 인코더. 공개되면 비교한다. `h-research` 라이선스라 연구용만.

평가 하위 집합: 전체 외에 **"텍스트 중립·음성 부정"** 집합과 **발화 끝 운율 특징 추가 효과**를 따로 보고한다.

**2. 오디오 LLM 비교(선택)**: Kanana-o·Qwen3-Omni·HCX Omni 제로샷 감정 판단은 **자체 녹음 소규모 세트**로만 잰다. AI Hub 원본은 외부 API로 보내지 않는다. HCX Omni는 로컬 실행이 가능하지만 16GB에서는 양자화가 필요하다.

**3. TTS 쇼트리스트(2주 실험)**
- 상용: Typecast `ssfm-v31`(현행. compose로 preset 혼합 가능성 확인), ElevenLabs v4 Turbo, Gemini 3.8 Flash-Lite TTS, **Kanana-o API**(약관·가격 확인 뒤 한국어 네이티브 스타일 지시 비교군).
- 오픈소스: Qwen3-TTS 1.7B CustomVoice(Sohee) 제로샷 → 필요하면 0.6B 단일 화자 SFT. **Chatterbox Multilingual V3**는 MIT라 상용 여유가 크다. 한국어 품질부터 측정한다.
- 평가 항목에 "문말 억양(저조 끝맺음 여부)"과 "맞장구 기능별 자연스러움"을 더한다(Q5).

**4. 데이터 신청 우선순위**
1. **KEMDy19/KEMDy20**(ETRI 나눔): 교차 코퍼스 평가. K노트 기준선 UA 66.3%와 직접 비교. 신청 시 상업 이용 조항을 먼저 확인한다.
2. **K-EmoCon**(Zenodo): 목적을 "자기보고 vs 관찰자 라벨 차이 분석, 비상업 연구"로 구체적으로 적는다. 평가 전용.
3. **AI Hub 공감형 대화 71305**: 응답 유형 분류·통계. 로컬 처리만.
4. **AI Hub 감성 및 발화스타일 동시 고려 음성합성 데이터**: 오픈 TTS 위로 말투 미세조정 후보. 규모 확인 뒤 신청.
5. (선택) 감성 대화 말뭉치 86: 음성 1만 문장. 감정 표현 다양성 보조.

**5. 문서 반영**: D노트의 Kanana-o 상태("정식 공개 미확인")를 "2026-03-04 정식 출시 표기, 약관·가격 미확인"으로 고친다. Wiki `overview-app-design`의 "구현에서 달라진 점"은 코드 변경이 아니므로 해당 없음.

### Gaps
- 16GB에서 Whisper-large-v3 + LoRA를 4.48M 구간 전량으로 돌릴 때의 처리 시간은 실측이 필요하다(A노트 §6과 같음).
- Kanana-o·HCX Omni 라이선스의 상용 조건 원문, Chatterbox V3 한국어 품질은 모두 직접 확인이 필요하다.
