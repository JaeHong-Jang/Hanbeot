"""M8 GRU 순방향: torch.nn.GRU와 같은 값을 내는가 (고정값은 무작위 초기화 GRU, 11_실험 export)."""

import json
from pathlib import Path

import pytest

from app.domain.context_model import WINDOW, PastTurn, hidden_negative, padded_sequence, turn_features
from app.services.context_model import weights_from_spec

FIXTURE = Path(__file__).parents[2] / "fixtures" / "context_gru_cases.json"


def turns_from_rows(rows: list[list[float]]) -> list[PastTurn]:
    """고정값의 8차원 행 → PastTurn. SER이 모두 0이면 None(짧은 턴)으로 둔다."""
    turns = []
    for row in rows:
        ser = tuple(row[3:6])
        turns.append(PastTurn(text_probs=tuple(row[:3]), ser_probs=None if not any(ser) else ser,
                              same_speaker=row[6] == 1.0, duration_sec=pow(2.718281828459045, row[7]) - 1))
    return turns


def test_matches_torch_gru() -> None:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    weights = weights_from_spec(data["model"])
    for case in data["cases"]:
        assert hidden_negative(turns_from_rows(case["x"]), weights) == pytest.approx(case["L"], abs=1e-5)


def test_features_and_padding() -> None:
    turn = PastTurn(text_probs=(0.2, 0.3, 0.5), ser_probs=None, same_speaker=True, duration_sec=0.0)
    assert turn_features(turn) == (0.2, 0.3, 0.5, 0.0, 0.0, 0.0, 1.0, 0.0)
    padded = padded_sequence([turn] * 12)
    assert len(padded) == WINDOW and padded[-1] == turn_features(turn)
    assert padded_sequence([turn])[0] == (0.0,) * 8
