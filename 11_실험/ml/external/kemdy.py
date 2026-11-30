"""KEMDy19·KEMDy20(ETRI) → manifest. 라벨은 외부 평가자 합의(Total Evaluation) = 지각(perceived) 라벨.

폴더(ETRI 나눔 페이지 설명 기준, v1.2):
  `<root>/annotation/*.csv`(세션별 평가 결과), `<root>/wav/**/<Segment ID>.wav`(+ 같은 이름 .txt).
CSV 열 이름은 버전마다 조금 다를 수 있어 고정 위치 대신 머리줄에서 찾는다.
- "Segment ID" 열, "Total Evaluation"으로 시작하는 열(= 합의 감정), 그다음 두 열(= 합의 Valence, Arousal)
- 머리줄 바로 아래 줄이 "Emotion/Valence/Arousal" 같은 하위 머리줄이면 건너뛴다
- 감정이 "neutral;happy"처럼 여럿이면(동률) 애매하므로 뺀다. 오타 "disqust"는 disgust로 본다
데이터를 받으면 실제 CSV 머리줄을 `11_실험/기록`에 적고, 다르면 이 파서를 고친다(테스트 고정값 추가).

라벨 체계
- 4class: happy·angry·sad·neutral만(KEMDy19 LOSO UA 66.3, Hyeon 2024 arXiv 2410.12416과 같은 범주)
- 3pol : happy → pos, neutral → neu, angry·sad·fear·disgust → neg, surprise는 뺌(Tompkins ICASSP 2023 관례)

화자·묶음(fold)
- KEMDy19: 성우 40명(세션 20개 × 남녀). Segment ID 예 `Sess01_impro01_F001` → 화자 `KEMDy19_Sess01_F`,
  fold = 화자(LOSO 40겹)
- KEMDy20: 일반인 80명(세션 40개 × 2명). Segment ID 예 `Sess01_script01_User002M_001` → 화자 `KEMDy20_User002M`,
  fold = 세션(같은 대화 짝을 함께 둬 상대 목소리 누화 차단)

사용: python -m external.kemdy --corpus kemdy20 --root 09_데이터/raw/sensitive/KEMDy20_v1_2 --scheme 3pol
출력: 09_데이터/interim/<corpus>/manifest_<scheme>.jsonl.gz
"""

from __future__ import annotations

import argparse
import csv
import re
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any, NamedTuple

from external.common import INTERIM, REPO, audio_fields, convert_wav, needs_resample, read_text, write_manifest

FOUR = {"happy": "happy", "angry": "angry", "sad": "sad", "neutral": "neutral"}
POLARITY = {"happy": "pos", "neutral": "neu", "angry": "neg", "sad": "neg", "fear": "neg", "disgust": "neg"}
SCHEMES = {"4class": FOUR, "3pol": POLARITY}
TYPO = {"disqust": "disgust", "surprised": "surprise", "angery": "angry"}


class Annotation(NamedTuple):
    segment_id: str
    emotion: str  # 정규화한 단일 감정. 동률이면 "a;b" 그대로
    valence: float | None
    arousal: float | None


def normalize_emotion(raw: str) -> str:
    parts = [TYPO.get(p.strip().lower(), p.strip().lower()) for p in raw.split(";") if p.strip()]
    return ";".join(parts)


def to_float(value: str) -> float | None:
    try:
        return float(value)
    except ValueError:
        return None


def header_positions(rows: list[list[str]]) -> tuple[int, int, int] | None:
    """(머리줄 번호, Segment ID 열, Total Evaluation 열). 없으면 None."""
    for index, row in enumerate(rows[:5]):
        cells = [cell.strip() for cell in row]
        if "Segment ID" in cells:
            total = next((col for col, cell in enumerate(cells) if cell.startswith("Total Evaluation")), None)
            if total is not None:
                return index, cells.index("Segment ID"), total
    return None


def parse_annotation(path: Path) -> list[Annotation]:
    with path.open(encoding="utf-8-sig", errors="replace", newline="") as handle:
        rows = list(csv.reader(handle))
    found = header_positions(rows)
    if found is None:
        raise ValueError(f"머리줄(Segment ID, Total Evaluation)을 찾지 못함: {path}")
    head, seg_col, total_col = found
    start = head + 1
    if start < len(rows) and any(cell.strip().lower() == "emotion" for cell in rows[start]):
        start += 1  # 하위 머리줄(Emotion, Valence, Arousal)
    out = []
    for row in rows[start:]:
        if len(row) <= total_col or not row[seg_col].strip():
            continue
        valence = to_float(row[total_col + 1]) if len(row) > total_col + 1 else None
        arousal = to_float(row[total_col + 2]) if len(row) > total_col + 2 else None
        out.append(Annotation(row[seg_col].strip(), normalize_emotion(row[total_col]), valence, arousal))
    return out


def speaker_and_fold(corpus: str, segment_id: str) -> tuple[str, str]:
    """(speaker_id, fold). 형식이 다르면 ValueError."""
    session = re.search(r"Sess(?:ion)?(\d+)", segment_id)
    if session is None:
        raise ValueError(f"세션을 못 찾음: {segment_id}")
    sess = f"Sess{int(session.group(1)):02d}"
    if corpus == "kemdy20":
        user = re.search(r"(User\d+[MF])", segment_id)
        if user is None:
            raise ValueError(f"화자를 못 찾음: {segment_id}")
        return f"KEMDy20_{user.group(1)}", f"KEMDy20_{sess}"
    gender = re.search(r"_([MF])\d+$", segment_id)
    if gender is None:
        raise ValueError(f"성별 표시를 못 찾음: {segment_id}")
    speaker = f"KEMDy19_{sess}_{gender.group(1)}"
    return speaker, speaker


def index_wavs(root: Path) -> dict[str, Path]:
    return {path.stem: path for path in root.rglob("*.wav")}


def map_label(emotion: str, scheme: str) -> str | None:
    if ";" in emotion:
        return None
    return SCHEMES[scheme].get(emotion)


def build_rows(corpus: str, root: Path, scheme: str, convert: bool = True) -> Iterator[dict[str, Any]]:
    wavs = index_wavs(root / "wav" if (root / "wav").exists() else root)
    seen: set[str] = set()
    for csv_path in sorted((root / "annotation").glob("*.csv")):
        for note in parse_annotation(csv_path):
            label = map_label(note.emotion, scheme)
            wav = wavs.get(note.segment_id)
            if label is None or wav is None or note.segment_id in seen:
                continue
            seen.add(note.segment_id)
            if convert and needs_resample(wav):
                wav = convert_wav(wav, INTERIM / corpus / "wav16k" / f"{note.segment_id}.wav")
            speaker, fold = speaker_and_fold(corpus, note.segment_id)
            txt = wavs[note.segment_id].with_suffix(".txt")
            yield {
                "id": f"{corpus}_{note.segment_id}", "speaker_id": speaker, "fold": fold, "split": "test",
                "label": label, "label_scheme": scheme, "emotion_raw": note.emotion,
                "valence": note.valence, "arousal": note.arousal,
                "source": corpus, "license": "research-only", "target_kind": "perceived",
                "text": read_text(txt) if txt.exists() else "",
                **audio_fields(wav),
            }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", choices=["kemdy19", "kemdy20"], required=True)
    parser.add_argument("--root", type=Path, required=True, help="압축을 푼 폴더(annotation/, wav/가 있는 곳)")
    parser.add_argument("--scheme", choices=sorted(SCHEMES), default="3pol")
    args = parser.parse_args()
    root = args.root if args.root.is_absolute() else REPO / args.root
    rows = list(build_rows(args.corpus, root, args.scheme))
    out = INTERIM / args.corpus / f"manifest_{args.scheme}.jsonl.gz"
    write_manifest(out, rows)
    print(f"{out}: {len(rows)}행, 화자 {len({r['speaker_id'] for r in rows})}, fold {len({r['fold'] for r in rows})}, "
          f"라벨 {dict(Counter(r['label'] for r in rows))}")


if __name__ == "__main__":
    main()
