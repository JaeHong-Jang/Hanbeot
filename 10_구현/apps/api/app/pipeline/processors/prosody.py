"""M2 운율 추출: 사용자 턴 파형 → 운율 원값 (parselmouth).

정의는 `11_실험/ml/mismatch/prosody.py`와 같다(앱은 11_실험을 import하지 않으므로 같은 정의를 다시 구현).
같은 값이 나오는지는 tests/unit/pipeline/test_prosody.py가 ml 구현으로 계산해 둔 기준값과 비교한다.
- f0: 유성 프레임 F0 중앙값(반음, 100Hz 기준) / f0_range: 10~90 백분위 폭(반음)
- loudness: 유성 프레임 세기 평균(dB) / pause_ratio: 첫~끝 유성 사이에서 최대 −25dB 아래인 10ms 프레임 비율
- speech_rate: 한글 음절 수 / (말한 시간 − 쉼) / strain: 유성 프레임 중 HNR < 7dB 비율
- duration, final_lengthening(마지막 유성 구간 길이): 짧은 턴 단서
- response_delay는 오디오가 아니라 재생 끝 → 말 시작 시각(pipecat_turn)에서 온다.
parselmouth가 없으면(voice extra 미설치) None → 판정은 운율 없이(SER·맥락) 한다.
"""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass

SAMPLE_RATE = 16000
STEP = 0.01
HANGUL = re.compile(r"[가-힣]")


@dataclass(frozen=True)
class ProsodyRaw:
    """턴 하나의 운율 원값. 유성음이 거의 없으면 duration 말고는 NaN."""

    pause_ratio: float
    speech_rate: float
    loudness: float
    f0: float
    f0_range: float
    strain: float
    duration: float
    final_lengthening: float


def unvoiced(duration: float) -> ProsodyRaw:
    nan = math.nan
    return ProsodyRaw(nan, nan, nan, nan, nan, nan, duration, nan)


def last_voiced_run_frames(voiced: Sequence[bool]) -> int:
    """마지막 유성 연속 구간의 프레임 수."""
    count = 0
    for flag in reversed(voiced):
        if flag:
            count += 1
        elif count:
            break
    return count


def extract(wave: Sequence[float], text: str) -> ProsodyRaw | None:
    """16kHz mono 파형(-1~1)과 전사 → 운율. parselmouth가 없으면 None."""
    try:
        import numpy as np
        import parselmouth
    except ImportError:
        return None
    duration = len(wave) / SAMPLE_RATE
    if duration < 0.2:
        return unvoiced(duration)
    sound = parselmouth.Sound(np.asarray(wave, dtype=np.float64), sampling_frequency=SAMPLE_RATE)
    f0 = sound.to_pitch(time_step=STEP, pitch_floor=75, pitch_ceiling=500).selected_array["frequency"]
    voiced = f0 > 0
    if voiced.sum() < 5:
        return unvoiced(duration)
    db = sound.to_intensity(time_step=STEP, minimum_pitch=75).values[0]
    frames = min(len(db), len(voiced))
    db, voiced, f0 = db[:frames], voiced[:frames], f0[:frames]
    if voiced.sum() < 5:
        return unvoiced(duration)
    first, last = np.flatnonzero(voiced)[[0, -1]]
    span = db[first:last + 1]
    pauses = span < (span.max() - 25)
    speaking = max((last - first + 1) * STEP - pauses.sum() * STEP, STEP)
    harmonicity = sound.to_harmonicity_cc(time_step=STEP, minimum_pitch=75).values[0][:frames]
    tones = 12 * np.log2(f0[voiced] / 100.0)
    return ProsodyRaw(
        pause_ratio=float(pauses.mean()),
        speech_rate=float(len(HANGUL.findall(text)) / speaking),
        loudness=float(np.mean(db[voiced])),
        f0=float(np.median(tones)),
        f0_range=float(np.percentile(tones, 90) - np.percentile(tones, 10)),
        strain=float(np.mean(harmonicity[voiced] < 7.0)),
        duration=duration,
        final_lengthening=last_voiced_run_frames(voiced.tolist()) * STEP,
    )
