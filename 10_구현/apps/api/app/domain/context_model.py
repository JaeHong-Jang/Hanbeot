"""맥락 모델 M8 v0 순방향 계산 (파이프라인 설계 §3 M8, 11_실험/기록/E002 §7).

직전 10턴(양쪽 화자)의 감정 흐름 → 숨은 부정 확률 L. 이번 턴은 보지 않는다(이번 턴 목소리는 M9의 VLI·p_ser로만).
무게는 학습 산출물(JSON)을 `services/context_model.py`가 읽어 `GruWeights`로 넘긴다. 이 모듈은 계산만 한다.
torch.nn.GRU와 같은 식(게이트 순서 r, z, n):
  r = σ(W_ir x + b_ir + W_hr h + b_hr), z = σ(W_iz x + b_iz + W_hz h + b_hz)
  n = tanh(W_in x + b_in + r ⊙ (W_hn h + b_hn)), h' = (1 − z) ⊙ n + z ⊙ h
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

WINDOW = 10
FEATURES = 8
Matrix = tuple[tuple[float, ...], ...]
Vector = tuple[float, ...]


@dataclass(frozen=True)
class PastTurn:
    """직전 턴 하나의 특징. SER은 1.5초 미만 턴이면 None(0으로 채움)."""

    text_probs: Vector  # 텍스트 3극성 (neg, neu, pos)
    ser_probs: Vector | None  # SER 3극성 보정 확률 (neg, neu, pos)
    same_speaker: bool  # 사용자 본인 턴인가(한벗 턴이면 False)
    duration_sec: float


@dataclass(frozen=True)
class GruWeights:
    """1층 GRU + 선형 출력. 모양: weight_ih (3H, 8), weight_hh (3H, H), 편향 3H, out_weight H."""

    weight_ih: Matrix
    weight_hh: Matrix
    bias_ih: Vector
    bias_hh: Vector
    out_weight: Vector
    out_bias: float

    @property
    def hidden(self) -> int:
        return len(self.weight_hh[0])


def turn_features(turn: PastTurn) -> Vector:
    """학습과 같은 8차원: [텍스트 3, SER 3, 같은 화자, log1p(길이)]."""
    ser = turn.ser_probs if turn.ser_probs is not None else (0.0, 0.0, 0.0)
    return (*turn.text_probs, *ser, float(turn.same_speaker), math.log1p(turn.duration_sec))


def padded_sequence(turns: Sequence[PastTurn]) -> list[Vector]:
    """오래된 것부터 최근 WINDOW개, 앞쪽을 0으로 채워 길이 WINDOW."""
    recent = [turn_features(turn) for turn in turns[-WINDOW:]]
    zeros: Vector = (0.0,) * FEATURES
    return [zeros] * (WINDOW - len(recent)) + recent


def matvec(matrix: Sequence[Sequence[float]], vector: Sequence[float]) -> list[float]:
    return [sum(w * v for w, v in zip(row, vector, strict=True)) for row in matrix]


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def gru_step(x: Vector, h: list[float], weights: GruWeights) -> list[float]:
    """GRU 한 걸음."""
    size = weights.hidden
    gi = [a + b for a, b in zip(matvec(weights.weight_ih, x), weights.bias_ih, strict=True)]
    gh = [a + b for a, b in zip(matvec(weights.weight_hh, h), weights.bias_hh, strict=True)]
    reset = [sigmoid(gi[k] + gh[k]) for k in range(size)]
    update = [sigmoid(gi[size + k] + gh[size + k]) for k in range(size)]
    candidate = [math.tanh(gi[2 * size + k] + reset[k] * gh[2 * size + k]) for k in range(size)]
    return [(1 - update[k]) * candidate[k] + update[k] * h[k] for k in range(size)]


def hidden_negative(turns: Sequence[PastTurn], weights: GruWeights) -> float:
    """직전 턴들 → 숨은 부정 확률 L (0~1). 직전 턴이 없어도 0 패딩 10걸음을 돈다(학습과 같음)."""
    h = [0.0] * weights.hidden
    for x in padded_sequence(turns):
        h = gru_step(x, h, weights)
    logit = sum(w * v for w, v in zip(weights.out_weight, h, strict=True)) + weights.out_bias
    return sigmoid(logit)
