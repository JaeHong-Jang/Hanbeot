"""MSP-Podcast(UT Dallas) → manifest. 라벨은 평가자 합의 범주(EmoClass) = 지각(perceived) 라벨.

폴더(공식 배포): `<root>/Labels/labels_consensus.csv`, `<root>/Audios/<FileName>`.
CSV 열: FileName, EmoClass, EmoAct, EmoVal, EmoDom, SpkrID, Gender, Split_Set(Train/Development/Test1/Test2/Test3).
EmoClass 코드: A 화남, S 슬픔, H 기쁨, U 놀람, F 두려움, D 혐오, C 경멸, N 중립, O 기타, X 합의 없음.

3pol(Tompkins 외, ICASSP 2023, 3클래스 UA 51.4 / 다중 과제 53.6과 같은 매핑)
- H → pos, N → neu, S·A·D·F·C → neg
- U(놀람)·O(기타)·X(합의 없음)는 뺀다. Train → train, Development → dev, Test1 → test(시험). Test2·Test3은 뺀다.
화자: SpkrID. 알 수 없으면(Unknown) 파일명의 팟캐스트 번호로 묶는다(같은 방송 = 같은 화자일 가능성).

사용: python -m external.msp_podcast --root 09_데이터/raw/sensitive/MSP-Podcast
출력: 09_데이터/interim/msp_podcast/manifest_3pol.jsonl.gz
"""

from __future__ import annotations

import argparse
import csv
import re
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from external.common import INTERIM, REPO, audio_fields, convert_wav, needs_resample, write_manifest

POLARITY = {"H": "pos", "N": "neu", "S": "neg", "A": "neg", "D": "neg", "F": "neg", "C": "neg"}
SPLITS = {"Train": "train", "Development": "dev", "Test1": "test"}


def speaker_of(row: dict[str, str]) -> str:
    spk = (row.get("SpkrID") or "").strip()
    if spk and spk.lower() != "unknown":
        return f"msp_{spk}"
    podcast = re.search(r"_(\d+)_\d+", row["FileName"])
    return f"msp_podcast{podcast.group(1)}" if podcast else f"msp_{row['FileName']}"


def iter_labels(csv_path: Path) -> Iterator[dict[str, str]]:
    with csv_path.open(encoding="utf-8-sig", newline="") as handle:
        yield from csv.DictReader(handle)


def build_rows(root: Path, convert: bool = True) -> Iterator[dict[str, Any]]:
    for row in iter_labels(root / "Labels" / "labels_consensus.csv"):
        label = POLARITY.get(row["EmoClass"].strip())
        split = SPLITS.get(row["Split_Set"].strip())
        wav = root / "Audios" / row["FileName"]
        if label is None or split is None or not wav.exists():
            continue
        if convert and needs_resample(wav):
            wav = convert_wav(wav, INTERIM / "msp_podcast" / "wav16k" / row["FileName"])
        yield {
            "id": f"msp_{Path(row['FileName']).stem}", "speaker_id": speaker_of(row), "split": split,
            "ext_split": row["Split_Set"].strip(), "label": label, "label_scheme": "3pol",
            "emotion_raw": row["EmoClass"].strip(), "valence": float(row["EmoVal"]) if row.get("EmoVal") else None,
            "source": "msp_podcast", "license": "research-only", "target_kind": "perceived",
            **audio_fields(wav),
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    root = args.root if args.root.is_absolute() else REPO / args.root
    rows = list(build_rows(root))
    out = INTERIM / "msp_podcast" / "manifest_3pol.jsonl.gz"
    write_manifest(out, rows)
    splits, labels = Counter(r["split"] for r in rows), Counter(r["label"] for r in rows)
    print(f"{out}: {len(rows)}행, 분할 {dict(splits)}, 라벨 {dict(labels)}")


if __name__ == "__main__":
    main()
