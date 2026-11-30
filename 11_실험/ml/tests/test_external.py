"""외부 코퍼스 로더·프로토콜 테스트. 실제 데이터 없이 작은 합성 파일로."""

from pathlib import Path

import jsonschema
import numpy as np
import pytest
import soundfile as sf

import external.common as common
from common.manifest import load_schema
from external.evaluate import loso_folds, official_fold
from external.kemdy import build_rows as kemdy_rows
from external.kemdy import map_label, normalize_emotion, parse_annotation, speaker_and_fold
from external.msp_podcast import build_rows as msp_rows


def write_wav(path: Path, seconds: float = 0.5, rate: int = 16000, channels: int = 1) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    wave = np.sin(np.linspace(0, 200, int(seconds * rate))).astype(np.float32)
    sf.write(str(path), np.stack([wave] * channels, axis=1) if channels > 1 else wave, rate)


KEMDY20_CSV = (
    "Numb,Wav,,ECG,,E4-EDA,,E4-TEMP,,Segment ID,Total Evaluation,,,Eval01F,,\n"
    ",start,end,start,end,start,end,start,end,,Emotion,Valence,Arousal,Emotion,Valence,Arousal\n"
    "1,0,1,,,,,,,Sess01_script01_User002M_001,neutral,3.0,3.1,neutral,3,3\n"
    "2,1,2,,,,,,,Sess01_script01_User002M_002,happy,4.2,3.5,happy,4,3\n"
    "3,2,3,,,,,,,Sess01_script01_User001F_001,neutral;happy,3.5,3,happy,4,3\n"
    "4,3,4,,,,,,,Sess01_script01_User001F_002,disqust,1.8,3.9,disqust,2,4\n"
    "5,4,5,,,,,,,Sess01_script01_User001F_003,surprise,3.2,4.1,surprise,3,4\n"
)


def test_parse_annotation_with_subheader(tmp_path: Path) -> None:
    path = tmp_path / "Sess01_eval.csv"
    path.write_text(KEMDY20_CSV, encoding="utf-8")
    notes = parse_annotation(path)
    assert [n.segment_id for n in notes][:2] == ["Sess01_script01_User002M_001", "Sess01_script01_User002M_002"]
    assert notes[1].emotion == "happy" and notes[1].valence == 4.2
    assert notes[3].emotion == "disgust"  # 오타 정규화


def test_parse_annotation_without_subheader(tmp_path: Path) -> None:
    path = tmp_path / "Session01_F_res.csv"
    path.write_text("Segment ID,Total Evaluation,,\nSess01_impro01_F001,Sad,2.1,2.0\n", encoding="utf-8")
    assert parse_annotation(path)[0].emotion == "sad"


def test_parse_annotation_rejects_unknown_header(tmp_path: Path) -> None:
    path = tmp_path / "x.csv"
    path.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(ValueError):
        parse_annotation(path)


def test_labels_and_speakers() -> None:
    assert normalize_emotion(" Neutral ; Happy") == "neutral;happy"
    assert map_label("neutral;happy", "3pol") is None
    assert map_label("surprise", "3pol") is None
    assert map_label("fear", "4class") is None
    assert map_label("disgust", "3pol") == "neg"
    assert speaker_and_fold("kemdy20", "Sess03_script02_User005F_010") == ("KEMDy20_User005F", "KEMDy20_Sess03")
    assert speaker_and_fold("kemdy19", "Sess12_impro03_M015") == ("KEMDy19_Sess12_M", "KEMDy19_Sess12_M")


def test_kemdy_manifest_rows_match_schema(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(common, "REPO", tmp_path)
    root = tmp_path / "KEMDy20"
    (root / "annotation").mkdir(parents=True)
    (root / "annotation" / "Sess01_eval.csv").write_text(KEMDY20_CSV, encoding="utf-8")
    for seg in ("Sess01_script01_User002M_001", "Sess01_script01_User002M_002", "Sess01_script01_User001F_002"):
        write_wav(root / "wav" / "Session01" / f"{seg}.wav")
        (root / "wav" / "Session01" / f"{seg}.txt").write_bytes("괜찮아요".encode("cp949"))
    rows = list(kemdy_rows("kemdy20", root, "3pol"))
    assert [r["label"] for r in rows] == ["neu", "pos", "neg"]
    assert rows[0]["text"] == "괜찮아요"
    assert rows[0]["audio_path"].startswith("KEMDy20/wav/")
    schema = load_schema()
    for row in rows:
        jsonschema.validate(row, schema)


def test_msp_mapping_splits_and_unknown_speaker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(common, "REPO", tmp_path)
    root = tmp_path / "MSP"
    (root / "Labels").mkdir(parents=True)
    lines = ["FileName,EmoClass,EmoAct,EmoVal,EmoDom,SpkrID,Gender,Split_Set"]
    cases = [("MSP-PODCAST_0001_0001.wav", "H", "12", "Train"), ("MSP-PODCAST_0001_0002.wav", "C", "12", "Development"),
             ("MSP-PODCAST_0002_0001.wav", "N", "Unknown", "Test1"), ("MSP-PODCAST_0002_0002.wav", "U", "7", "Test1"),
             ("MSP-PODCAST_0003_0001.wav", "X", "8", "Train"), ("MSP-PODCAST_0003_0002.wav", "S", "8", "Test2")]
    for name, emo, spk, split in cases:
        lines.append(f"{name},{emo},4.0,4.5,4.0,{spk},Female,{split}")
        write_wav(root / "Audios" / name)
    (root / "Labels" / "labels_consensus.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    rows = list(msp_rows(root))
    assert [(r["label"], r["split"]) for r in rows] == [("pos", "train"), ("neg", "dev"), ("neu", "test")]
    assert rows[2]["speaker_id"] == "msp_podcast0002"


def test_convert_to_16k_mono(tmp_path: Path) -> None:
    src, dst = tmp_path / "a.wav", tmp_path / "out" / "a.wav"
    write_wav(src, seconds=1.0, rate=44100, channels=2)
    common.convert_wav(src, dst)
    info = sf.info(str(dst))
    assert (info.samplerate, info.channels) == (16000, 1)
    assert abs(info.frames - 16000) <= 2


def test_loso_folds_are_disjoint() -> None:
    rows = [{"fold": f"g{i % 6}", "split": "test"} for i in range(60)]
    folds = loso_folds(rows)
    assert len(folds) == 6
    for fold in folds:
        held = {rows[i]["fold"] for i in fold.test}
        assert len(held) == 1
        assert not set(fold.train) & set(fold.dev) and not set(fold.train) & set(fold.test)
        assert not held & {rows[i]["fold"] for i in fold.train} and len(fold.dev) > 0


def test_official_fold_uses_split_field() -> None:
    rows = [{"split": s} for s in ("train", "train", "dev", "test")]
    fold = official_fold(rows)
    assert (list(fold.train), list(fold.dev), list(fold.test)) == ([0, 1], [2], [3])
