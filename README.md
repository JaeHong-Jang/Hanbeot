# Hanbeot (한벗)

속마음을 털어놓을 곳이 없는 사람을 위한 음성 기반 개인 맞춤형 AI 친구. 팀 문워크.

## 하네스 구조

| 폴더 | 내용 |
|---|---|
| `_체계/` | 하네스 지도(`_체계/README.md`), 도구(Wiki 뷰어·보고서 생성기·Scopus 수집) |
| `00_제출/` | 제출한 보고서 최종본 |
| `01_전략/` | **마스터 플랜**, v3 계획, 구현·감정 인식 계획, 창업 딥리서치 |
| `02_제품/` | 앱 설계서 (기능·화면·요구사항) |
| `03_에이전트/` | 공감 대화 시스템 설계, 프롬프트, 대화 평가 |
| `04_아키텍처/` | 모듈 구조, ADR |
| `05_리서치/` | 논문·조사 노트 (출처 + 등급) |
| `06_증빙/` · `07_원천/` | 권한·IRB 원본, 논문 PDF (git 제외, README만) |
| `08_본선/` | 공모전 본선 자료 |
| `09_데이터/` | 데이터 사전·스키마·데이터 카드 (원본은 git 제외) |
| `10_구현/` | `apps/web`(React+Vite), `apps/api`(FastAPI+Pipecat), `packages/contracts`, `infra/`, `scripts/` |
| `11_실험/` | `ml/`(SER·위기·턴·지연 실험), `기록/`(실험 카드) |
| `12_기준/` | 코딩·평가·표현 기준 |
| `.omc/` | LLM Wiki — 뷰어 `python3 _체계/도구/wiki_server.py` |

## 시작

```bash
10_구현/scripts/dev-up.sh                                   # Postgres + pgvector, 마이그레이션
cd 10_구현/apps/api && uv sync && uv run uvicorn app.main:app --reload
cd 10_구현/apps/web && npm install && npm run dev
10_구현/scripts/lint-all.sh
```

코드 작업 전에 `CLAUDE.md`와 `12_기준/코딩-규약.md`를 읽는다. 지금 무엇을 하는지는 `01_전략/한벗 마스터 플랜 2026-11-28.md`.
