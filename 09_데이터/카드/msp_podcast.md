# 데이터 카드 — MSP-Podcast (UT Dallas, 영어 팟캐스트 자연 발화)

- **상태: 미신청**(2026-12-01). 신청 초안: `09_데이터/신청서_초안/MSP-Podcast_신청서.md`
- 용도: 외부 표준 평가. 같은 레시피(동결 Whisper + MLP)를 공식 Train/Development로 학습하고 **Test1**에서 3클래스 UA를 잰다.
  - 비교 기준: Tompkins 외 ICASSP 2023, v1.10 Test1, UA 51.4 / 다중 과제 53.6.
  - 05_리서치 F의 "가장 가까운 기준"이다.
- 권한: 학술 무료이고 FDP 데이터 이용 계약을 기관이 서명한다. 상업 이용은 별도 유료 라이선스다. 한벗 제품 학습에는 쓰지 않는다.
- 라벨: 평가자 합의 범주(EmoClass, 지각 라벨).
  - 3pol 매핑: H → pos, N → neu, S·A·D·F·C → neg. U·O·X는 뺀다(Tompkins와 같다).

## 둘 곳

- 원본: `09_데이터/raw/sensitive/MSP-Podcast/`(Audios/, Labels/labels_consensus.csv). git 제외, PC 밖 반출 금지.
- manifest: `09_데이터/interim/msp_podcast/manifest_3pol.jsonl.gz`

## 받은 뒤 실행할 것

```
cd 11_실험/ml
uv run python -m external.msp_podcast --root 09_데이터/raw/sensitive/MSP-Podcast
uv run python -m external.evaluate probe --protocol official --name msp_3pol \
    --manifest 09_데이터/interim/msp_podcast/manifest_3pol.jsonl.gz
uv run python -m external.evaluate zeroshot --name msp_zeroshot \
    --manifest 09_데이터/interim/msp_podcast/manifest_3pol.jsonl.gz       # 134(한국어) 모델 → 영어 교차 코퍼스
```

- 받은 버전이 v1.10이 아니면 Test1 구성이 다를 수 있다. 결과표에 버전을 적고, 같은 버전으로 낸 3클래스 수치가 있으면 함께 비교한다.
