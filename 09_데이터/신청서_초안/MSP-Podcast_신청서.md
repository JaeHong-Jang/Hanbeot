# MSP-Podcast 학술 라이선스 신청 초안 (UT Dallas MSP Lab)

작성 2026-12-01. **학교(기관)가 서명하는 계약**이다. 학생 개인 서명으로는 안 된다.

## 1. 확인된 사실 (2026-12-01 웹 확인)

| 항목 | 내용 |
|---|---|
| 페이지 | https://ecs.utdallas.edu/research/researchlabs/msp-lab/MSP-Podcast.html |
| 비용 | 학술 라이선스 무료. 기업은 별도 상업 라이선스(유료) |
| 계약서 | FDP 데이터 이전·이용 계약(Data Transfer and Use Agreement). 예시 PDF: https://ecs.utdallas.edu/research/researchlabs/msp-lab/publications/Busso-FDPDTUA_V2.pdf |
| 서명 | **기관에 서명 권한이 있는 사람**(보통 산학협력단·연구지원 부서). 지도교수가 연구 책임자(PI)로 기재 |
| 보내는 곳 | Prof. Carlos Busso (UT Dallas). 주소·메일은 페이지에서 확인 |
| 갱신 | 갱신하면 그해 업데이트를 받고, 갱신하지 않으면 받은 버전을 계속 쓴다 |
| 버전 | 2025년 논문 "The MSP-Podcast Corpus"(arXiv 2509.09791)가 최신 설명이다. 분할은 Train / Development / Test1 / Test2 / Test3. 비교 기준(Tompkins ICASSP 2023 3클래스 UA 51.4 / 53.6)은 **v1.10 Test1**이므로 받은 버전의 Test1이 v1.10과 같은지 확인한다 |

## 2. 신청 단계

1. 지도교수에게 PI를 부탁한다(계약서의 Recipient Scientist).
2. 페이지에서 최신 FDP 양식을 받는다. 아래 칸을 채운 뒤 **산학협력단 계약 담당**에게 기관 서명을 요청한다.
3. 서명본을 Prof. Busso에게 보낸다. 다운로드 안내가 오면 받는다.
4. 받은 데이터는 `09_데이터/raw/sensitive/MSP-Podcast/`(Audios/, Labels/)에 둔다(git 제외).

## 3. 칸별 제안 문구

- **Recipient Institution**: (학교 영문명), Industry-Academic Cooperation Foundation
- **Recipient Scientist (PI)**: (지도교수 영문명, 직함, 메일)
- **Project Title**: Speaker-independent speech emotion recognition for Korean conversational agents: cross-corpus benchmarking
- **Purpose / Statement of Work**:
  > The data will be used solely for non-commercial academic research. We will evaluate a speech emotion recognition model (trained on Korean conversational speech) and its training recipe on the official MSP-Podcast partitions (Train/Development/Test1), reporting results in academic publications with proper citation. The data will be stored on a single access-controlled workstation at the recipient institution, will not be redistributed, uploaded to third-party cloud services, or used to train commercial products.
- **Data**: MSP-Podcast corpus (current release), audio and labels
- **Term**: 1 year

## 4. 예상 소요와 다음 할 일

- 기관 서명에 1~4주(학교 내부 절차), 회신에 수일~수주가 걸린다(추정). **KEMDy보다 오래 걸리니 먼저 시작한다.**
- 받은 뒤에는 다음 순서로 한다.
  - `06_증빙/데이터권한_MSP-Podcast_<YYYY-MM-DD>.pdf`(서명된 계약서 + 승인 메일)를 저장한다.
  - `09_데이터/카드/msp_podcast.md` 상태를 갱신한다.
  - `python -m external.msp_podcast --root 09_데이터/raw/sensitive/MSP-Podcast`를 실행한다.
