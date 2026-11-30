# 데이터 카드 — KEMDy19·KEMDy20 (ETRI 한국어 멀티모달 감정)

- **상태: 미신청**(2026-12-01). 신청 초안: `09_데이터/신청서_초안/KEMDy_ETRI_신청서.md`
- 용도: 외부 표준 평가(마스터 플랜 S8, `05_리서치/논문 딥리서치 2026-11/F_SER_성능비교.md` §3). 학습 데이터로 쓰지 않는다.
- 권한: ETRI 나눔(nanum.etri.re.kr) 이용 동의서. 상업 조항은 동의서 본문을 확인한 뒤 여기에 적는다.
- 라벨: 외부 평가자 합의(지각 라벨, `target_kind: perceived`). 134의 자기보고와 성격이 다르다.

| | KEMDy19 | KEMDy20 |
|---|---|---|
| 화자 | 성우 40명(세션 20 × 남녀) | 일반인 80명(19~39세, 세션 40 × 2명) |
| 비교 기준 | 4감정 화자 독립 LOSO UA 66.3(Hyeon 2024) | 7감정 macro-F1 44.2(Jeong 2023, 세션 분할) |
| 우리 fold | 화자(40겹) | 세션(40겹, 대화 짝을 함께 둠) |

## 둘 곳

- 원본: `09_데이터/raw/sensitive/KEMDy19_v1_2/`, `.../KEMDy20_v1_2/` (annotation/, wav/). git 제외, PC 밖 반출 금지.
- manifest: `09_데이터/interim/kemdy19|kemdy20/manifest_{3pol,4class}.jsonl.gz`. 16kHz mono가 아니면 `wav16k/`로 변환해 둔다.

## 받은 뒤 실행할 것

```
cd 11_실험/ml
uv run python -m external.kemdy --corpus kemdy19 --root 09_데이터/raw/sensitive/KEMDy19_v1_2 --scheme 4class
uv run python -m external.kemdy --corpus kemdy20 --root 09_데이터/raw/sensitive/KEMDy20_v1_2 --scheme 3pol
uv run python -m external.evaluate probe --protocol loso --name kemdy19_4c \
    --manifest 09_데이터/interim/kemdy19/manifest_4class.jsonl.gz          # Hyeon 2024 UA 66.3과 비교
uv run python -m external.evaluate zeroshot --name kemdy20_zeroshot \
    --manifest 09_데이터/interim/kemdy20/manifest_3pol.jsonl.gz            # 134 모델 그대로(교차 코퍼스)
```

- 첫 실행 때 annotation CSV 머리줄을 `11_실험/기록`에 적는다. 파서(`external/kemdy.py`)가 가정한 "Segment ID / Total Evaluation(Emotion, Valence, Arousal)" 열과 다르면 파서와 테스트를 고친다.
