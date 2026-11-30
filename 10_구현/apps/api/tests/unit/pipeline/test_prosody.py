"""앱 운율 추출이 실험 쪽(11_실험/ml/mismatch/prosody.py)과 같은 값을 내는지.

EXPECTED는 2026-12-01에 ml 환경에서 같은 합성 신호로 `mismatch.prosody.extract`를 돌려 얻은 값이다.
정의를 바꾸면 양쪽을 함께 바꾸고 이 값을 다시 계산한다.
"""

import math

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("parselmouth")

from app.pipeline.processors.prosody import extract, last_voiced_run_frames  # noqa: E402

EXPECTED = {"pause_ratio": 0.130208, "speech_rate": 2.994012, "loudness": 86.035082, "f0": 7.020972,
            "f0_range": 4.052927, "strain": 0.006135, "duration": 2.0, "final_lengthening": 0.84}


def synthetic_wave() -> list[float]:
    sr = 16000
    rng = np.random.default_rng(0)
    t1 = np.arange(int(0.8 * sr)) / sr
    f = 180 + 12 * np.sin(2 * np.pi * 5 * t1)
    a = np.sin(2 * np.pi * np.cumsum(f) / sr) + 0.4 * np.sin(4 * np.pi * np.cumsum(f) / sr)
    gap = 0.003 * rng.normal(size=int(0.3 * sr))
    t2 = np.arange(int(0.9 * sr)) / sr
    b = 0.6 * np.sin(2 * np.pi * 150 * t2) + 0.2 * np.sin(4 * np.pi * 150 * t2)
    wave = (np.concatenate([a * 0.5, gap, b]) + 0.002 * rng.normal(size=int(2.0 * sr))).astype(np.float32)
    return [float(v) for v in wave]


def test_matches_ml_implementation() -> None:
    result = extract(synthetic_wave(), "괜찮아 정말")
    assert result is not None
    for name, value in EXPECTED.items():
        assert getattr(result, name) == pytest.approx(value, abs=1e-4), name


def test_short_or_silent_turn_is_mostly_nan() -> None:
    result = extract([0.0] * 1600, "응")
    assert result is not None and result.duration == 0.1 and math.isnan(result.f0)


def test_last_voiced_run() -> None:
    assert last_voiced_run_frames([True, True, False, True, True, True, False]) == 3
