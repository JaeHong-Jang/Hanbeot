"""M9 학습 데이터·평가 규칙 테스트: 대상 턴 판별, 말투, 수축 z, 온도, 문턱, AUC."""

import math

import numpy as np

from mismatch.build import shrunk_z, speech_level, target_cue
from mismatch.models import fit_temperature
from mismatch.train import auc, choose_tau, fit_logistic


def test_target_cue_takes_answer_forms_only() -> None:
    assert target_cue("괜찮아요 뭐") == "괜찮"
    assert target_cue("네 괜찮았어") == "괜찮"
    assert target_cue("그 제품 괜찮은 거 같아요") is None  # 꾸밈형 + 4어절째
    assert target_cue("괜찮은 제품이네요") is None
    assert target_cue("아니요 그냥 그래요") == "아니"
    assert target_cue("음 몰라 그냥") == "몰라"


def test_speech_level_by_last_word() -> None:
    assert speech_level("괜찮아요") == "jondaemal"
    assert speech_level("괜찮습니다.") == "jondaemal"
    assert speech_level("괜찮아") == "banmal"


def test_shrunk_z_moves_toward_group_with_few_personal_samples() -> None:
    group = (0.0, 1.0, 100)
    assert shrunk_z(2.0, (0.0, 1.0, 0), group, n0=10) == 2.0
    few = shrunk_z(2.0, (2.0, 1.0, 1), group, n0=10)
    many = shrunk_z(2.0, (2.0, 1.0, 1000), group, n0=10)
    assert 0 < many < few < 2.0
    assert shrunk_z(math.nan, (0.0, 1.0, 5), group, n0=10) == 0.0


def test_fit_temperature_softens_overconfident_probs() -> None:
    rng = np.random.default_rng(0)
    labels = rng.integers(0, 3, 2000)
    probs = np.full((2000, 3), 0.01)
    noisy = np.where(rng.random(2000) < 0.6, labels, rng.integers(0, 3, 2000))
    probs[np.arange(2000), noisy] = 0.98
    assert fit_temperature(probs, labels) > 1.5


def test_choose_tau_takes_most_confirms_meeting_hit_target() -> None:
    m = np.linspace(0, 1, 1000)
    y = (m > 0.8).astype(int)
    tau = choose_tau(m, y)
    assert abs((m >= tau).mean() - 0.15) < 0.01
    assert (y[m >= tau] == 1).mean() >= 0.45


def test_choose_tau_falls_back_to_ten_percent() -> None:
    m = np.linspace(0, 1, 1000)
    y = np.zeros(1000, dtype=int)
    assert abs((m >= choose_tau(m, y)).mean() - 0.10) < 0.01


def test_auc_perfect_and_random() -> None:
    assert auc(np.array([0.1, 0.2, 0.8, 0.9]), np.array([0, 0, 1, 1])) == 1.0
    assert auc(np.array([0.5, 0.5, 0.5, 0.5]), np.array([0, 1, 0, 1])) == 0.5


def test_fit_logistic_recovers_sign() -> None:
    rng = np.random.default_rng(1)
    x = rng.normal(size=(2000, 1))
    y = (rng.random(2000) < 1 / (1 + np.exp(-2 * x[:, 0]))).astype(float)
    assert fit_logistic(x, y)[0] > 1.0
