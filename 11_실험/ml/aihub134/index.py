"""AI Hub 134 라벨 JSON → 발화·대화·화자 색인 (표준 라이브러리만 사용).

입력: 09_데이터/raw/sensitive/aihub_134_{adult,teen}/{Training,Validation}/
출력: 09_데이터/interim/aihub134/
  - utterances.jsonl.gz   발화 한 줄 = 한 행 (오디오는 복사하지 않고 원본 경로·채널·시각만)
  - conversations.jsonl.gz 대화 한 줄 = 한 행
  - speakers.jsonl        화자 한 줄 = 한 행 (dataset 접두어로 성인·청소년 ID 충돌 방지)
  - index_report.json     개수·검증 결과

사용: python -m aihub134.index [--repo <저장소 루트>] [--workers 16]
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import zipfile
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path

DATASETS = {"adult": "aihub_134_adult", "teen": "aihub_134_teen"}
DATASET_PREFIX = {"adult": "A", "teen": "T"}
OFFICIAL_SPLITS = ("Training", "Validation")
SPEAKER_CHANNEL = {"Speaker1": 0, "Speaker2": 1}  # 실측: Speaker1 = 왼쪽(ch0), Speaker2 = 오른쪽(ch1)
LABEL_4CLASS = {"기쁨": "joy", "화남": "anger", "슬픔": "sad", "없음": "neutral"}
POLARITY = {"긍정": "pos", "부정": "neg", "중립": "neu"}


def parse_seconds(value: str) -> float:
    """'1,001.22'처럼 천 단위 쉼표가 있는 시각을 초로 바꾼다."""
    return float(str(value).replace(",", ""))


@dataclass(frozen=True)
class LabelFile:
    dataset: str  # adult | teen
    official_split: str  # Training | Validation
    env: str  # 실내 | 실외
    label_path: Path
    wav_path: Path | None


@dataclass
class Utterance:
    utt_id: str
    conv_id: str
    dataset: str
    official_split: str
    env: str
    speaker_id: str
    partner_id: str
    channel: int
    order: int  # 대화 안 발화 순서(0부터)
    start: float
    end: float
    text: str
    target: str  # 화자 표시 7감정
    polarity: str  # pos | neg | neu
    label4: str | None  # joy | anger | sad | neutral, 그 밖은 None
    level: str
    emotion_object: str
    verify_target: str
    verify_agrees: bool


def env_of(folder_name: str) -> str:
    return "실외" if "실외" in folder_name else "실내"


def wav_lookup(source_root: Path) -> dict[str, Path]:
    """원천데이터 폴더(압축 해제본)의 wav 파일명(확장자 제외) → 경로."""
    lookup: dict[str, Path] = {}
    for sub in sorted(source_root.iterdir()):
        if not sub.is_dir():
            continue
        for dirpath, _, filenames in os.walk(sub):
            for filename in filenames:
                if filename.endswith(".wav"):
                    lookup[filename[:-4]] = Path(dirpath) / filename
    return lookup


def iter_label_files(raw_root: Path) -> Iterator[LabelFile]:
    for dataset, folder in DATASETS.items():
        for official_split in OFFICIAL_SPLITS:
            split_root = raw_root / folder / official_split
            wavs = wav_lookup(split_root / "01.원천데이터")
            label_root = split_root / "02.라벨링데이터"
            for sub in sorted(label_root.iterdir()):
                if not sub.is_dir():
                    continue
                for dirpath, _, filenames in os.walk(sub):
                    for filename in sorted(filenames):
                        if filename.endswith(".json"):
                            stem = filename[:-5]
                            yield LabelFile(dataset, official_split, env_of(sub.name), Path(dirpath) / filename,
                                            wavs.get(stem))


def speaker_record(dataset: str, info: dict) -> dict:
    return {
        "speaker_id": DATASET_PREFIX[dataset] + info["ID"],
        "dataset": dataset,
        "age": info.get("Age", ""),
        "gender": info.get("Gender", ""),
        "occupation": info.get("Occupation", ""),
        "region": info.get("Residence", ""),
        "device": info.get("RecDevice", ""),
        "condition": info.get("Condition", ""),
    }


def parse_label_file(item: LabelFile) -> dict:
    """한 대화를 읽어 대화 행·화자 행·발화 행 목록을 돌려준다. 실패하면 error 키."""
    try:
        doc = json.loads(item.label_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        return {"error": f"{item.label_path.name}: {exc}"}
    conv_id = DATASET_PREFIX[item.dataset] + "_" + doc["File"]["FileName"]
    speakers = {no: speaker_record(item.dataset, doc[no]) for no in SPEAKER_CHANNEL}
    utterances: list[dict] = []
    bad_times = 0
    for order, raw in enumerate(doc["Conversation"]):
        speaker_no = raw.get("SpeakerNo")
        if speaker_no not in SPEAKER_CHANNEL:
            continue
        try:
            start, end = parse_seconds(raw["StartTime"]), parse_seconds(raw["EndTime"])
        except (KeyError, ValueError):
            bad_times += 1
            continue
        partner_no = "Speaker2" if speaker_no == "Speaker1" else "Speaker1"
        target = raw.get("SpeakerEmotionTarget", "")
        utt = Utterance(
            utt_id=f"{conv_id}_{raw.get('TextNo', order)}",
            conv_id=conv_id,
            dataset=item.dataset,
            official_split=item.official_split,
            env=item.env,
            speaker_id=speakers[speaker_no]["speaker_id"],
            partner_id=speakers[partner_no]["speaker_id"],
            channel=SPEAKER_CHANNEL[speaker_no],
            order=order,
            start=start,
            end=end,
            text=raw.get("Text", ""),
            target=target,
            polarity=POLARITY.get(raw.get("SpeakerEmotionCategory", ""), "unk"),
            label4=LABEL_4CLASS.get(target),
            level=raw.get("SpeakerEmotionLevel", ""),
            emotion_object=raw.get("SpeakerEmotionObject", ""),
            verify_target=raw.get("VerifyEmotionTarget", ""),
            verify_agrees=target == raw.get("VerifyEmotionTarget", ""),
        )
        utterances.append(asdict(utt))
    noise = doc.get("Noise", {})
    conversation = {
        "conv_id": conv_id,
        "dataset": item.dataset,
        "official_split": item.official_split,
        "env": item.env,
        "wav_path": str(item.wav_path) if item.wav_path else None,
        "label_path": str(item.label_path),
        "file_seconds": parse_seconds(doc["File"].get("FileLength", "0")),
        "speaker_ids": [speakers["Speaker1"]["speaker_id"], speakers["Speaker2"]["speaker_id"]],
        "snr": [noise.get("Speaker1SNR", ""), noise.get("Speaker2SNR", "")],
        "noise_type": [noise.get("Speaker1NoiseType", ""), noise.get("Speaker2NoiseType", "")],
        "n_utterances": len(utterances),
        "bad_times": bad_times,
    }
    return {"conversation": conversation, "speakers": list(speakers.values()), "utterances": utterances}


def zip_member_counts(raw_root: Path) -> list[dict]:
    """zip 중앙 디렉터리의 파일 수와 압축 해제 폴더의 파일 수를 비교한다(압축 해제 검증)."""
    rows: list[dict] = []
    for folder in DATASETS.values():
        for zip_path in sorted((raw_root / folder).rglob("*.zip")):
            extracted = zip_path.with_suffix("")
            with zipfile.ZipFile(zip_path) as archive:
                in_zip = sum(1 for info in archive.infolist() if not info.is_dir())
            on_disk = sum(len(files) for _, _, files in os.walk(extracted)) if extracted.is_dir() else 0
            rows.append({"zip": str(zip_path.relative_to(raw_root)), "in_zip": in_zip, "extracted": on_disk,
                         "match": in_zip == on_disk})
    return rows


def write_jsonl_gz(path: Path, rows: Iterator[dict]) -> int:
    count = 0
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            count += 1
    return count


def build_index(repo: Path, workers: int) -> dict:
    raw_root = repo / "09_데이터" / "raw" / "sensitive"
    out_dir = repo / "09_데이터" / "interim" / "aihub134"
    out_dir.mkdir(parents=True, exist_ok=True)
    items = list(iter_label_files(raw_root))
    missing_wav = [str(item.label_path.name) for item in items if item.wav_path is None]
    speakers: dict[str, dict] = {}
    errors: list[str] = []
    n_conv = n_utt = bad_times = 0
    with (gzip.open(out_dir / "utterances.jsonl.gz", "wt", encoding="utf-8") as utt_out,
          gzip.open(out_dir / "conversations.jsonl.gz", "wt", encoding="utf-8") as conv_out,
          ProcessPoolExecutor(max_workers=workers) as pool):
        for result in pool.map(parse_label_file, items, chunksize=64):
            if "error" in result:
                errors.append(result["error"])
                continue
            conversation = result["conversation"]
            for key in ("wav_path", "label_path"):  # 원본 위치는 raw/sensitive 기준 상대 경로로 남긴다
                if conversation[key]:
                    conversation[key] = os.path.relpath(conversation[key], raw_root)
            conv_out.write(json.dumps(conversation, ensure_ascii=False) + "\n")
            n_conv += 1
            bad_times += result["conversation"]["bad_times"]
            for speaker in result["speakers"]:
                speakers.setdefault(speaker["speaker_id"], speaker)
            for utt in result["utterances"]:
                utt_out.write(json.dumps(utt, ensure_ascii=False) + "\n")
                n_utt += 1
    with open(out_dir / "speakers.jsonl", "w", encoding="utf-8") as handle:
        for speaker in speakers.values():
            handle.write(json.dumps(speaker, ensure_ascii=False) + "\n")
    report = {
        "label_files": len(items),
        "conversations": n_conv,
        "utterances": n_utt,
        "speakers": len(speakers),
        "missing_wav": len(missing_wav),
        "missing_wav_examples": missing_wav[:10],
        "bad_times": bad_times,
        "parse_errors": len(errors),
        "parse_error_examples": errors[:10],
        "zip_check": zip_member_counts(raw_root),
    }
    (out_dir / "index_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--workers", type=int, default=16)
    args = parser.parse_args()
    report = build_index(args.repo, args.workers)
    summary = {k: v for k, v in report.items() if k != "zip_check"}
    summary["zip_mismatch"] = [row for row in report["zip_check"] if not row["match"]]
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
