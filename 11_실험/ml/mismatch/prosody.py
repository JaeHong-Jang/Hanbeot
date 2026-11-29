"""턴 오디오 → 운율 7개 + 짧은 턴 단서 (설계 M2, `domain/baseline.py` `Prosody`와 같은 이름·뜻).

- f0: 유성 프레임 F0 중앙값(반음, 100Hz 기준) / f0_range: 10~90 백분위 폭(반음)
- loudness: 유성 프레임 RMS dB / pause_ratio: 첫~끝 유성 사이에서 세기가 최대 −25dB 아래인 10ms 프레임 비율
- speech_rate: 한글 음절 수 / (말한 시간 − 쉼) / strain: 유성 프레임 중 HNR < 7dB 비율(기록용, 설계 §4.1)
- response_delay는 오디오가 아니라 manifest 시각(직전 상대 구간 끝 → 이 구간 시작)이라 build에서 넣는다
- 짧은 턴 단서: duration, final_lengthening(마지막 유성 구간 길이)
설계값: 피치 75~500Hz, 쉼 문턱 −25dB, HNR 7dB.
"""

from __future__ import annotations

import math
import re

import numpy as np
import parselmouth
from numpy.typing import NDArray

SAMPLE_RATE = 16000
STEP = 0.01
HANGUL = re.compile(r"[가-힣]")
FEATURES = ("pause_ratio", "speech_rate", "loudness", "f0", "f0_range", "strain", "duration", "final_lengthening")


def semitones(hz: NDArray[np.float64]) -> NDArray[np.float64]:
    return 12 * np.log2(hz / 100.0)


def voiced_runs(voiced: NDArray[np.bool_]) -> list[tuple[int, int]]:
    """유성 프레임 연속 구간 (시작, 끝+1) 목록."""
    edges = np.diff(np.concatenate([[0], voiced.astype(int), [0]]))
    return list(zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1), strict=True))


def extract(wave: NDArray[np.float32], text: str) -> dict[str, float]:
    """한 턴의 운율. 유성 프레임이 거의 없으면 NaN 값을 둔다(build에서 집단 평균으로 메움)."""
    duration = len(wave) / SAMPLE_RATE
    nan = {name: math.nan for name in FEATURES} | {"duration": duration}
    if duration < 0.2:
        return nan
    sound = parselmouth.Sound(wave.astype(np.float64), sampling_frequency=SAMPLE_RATE)
    pitch = sound.to_pitch(time_step=STEP, pitch_floor=75, pitch_ceiling=500)
    f0 = pitch.selected_array["frequency"]
    voiced = f0 > 0
    if voiced.sum() < 5:
        return nan
    intensity = sound.to_intensity(time_step=STEP, minimum_pitch=75)
    db = intensity.values[0]
    frames = min(len(db), len(voiced))
    db, voiced, f0 = db[:frames], voiced[:frames], f0[:frames]
    if voiced.sum() < 5:
        return nan
    first, last = np.flatnonzero(voiced)[[0, -1]]
    span = db[first:last + 1]
    pauses = span < (span.max() - 25)
    speaking = max((last - first + 1) * STEP - pauses.sum() * STEP, STEP)
    harmonicity = sound.to_harmonicity_cc(time_step=STEP, minimum_pitch=75).values[0][:frames]
    tones = semitones(f0[voiced])
    runs = voiced_runs(voiced)
    run_start, run_end = runs[-1]
    return {
        "pause_ratio": float(pauses.mean()),
        "speech_rate": float(len(HANGUL.findall(text)) / speaking),
        "loudness": float(np.mean(db[voiced])),
        "f0": float(np.median(tones)),
        "f0_range": float(np.percentile(tones, 90) - np.percentile(tones, 10)),
        "strain": float(np.mean(harmonicity[voiced] < 7.0)),
        "duration": duration,
        "final_lengthening": float((run_end - run_start) * STEP),
    }
