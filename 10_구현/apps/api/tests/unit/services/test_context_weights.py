from app.services.context_model import load_context_weights


def test_missing_weights_file_gives_none(tmp_path) -> None:
    assert load_context_weights(str(tmp_path / "none.json")) is None
