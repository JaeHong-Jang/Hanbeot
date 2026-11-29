"""위기 분류기 어댑터: 프롬프트가 실험 쪽과 같은 모양인지, 모델이 없으면 None인지."""

from app.services.crisis_classifier import LocalCrisisClassifier, build_prompt


def test_build_prompt_includes_context_and_text() -> None:
    prompt = build_prompt("지시", ["앞 말 하나"], "이번 말")
    assert prompt == "지시\n\n[앞선 사용자 말]\n- 앞 말 하나\n\n[이번 말]\n이번 말\n\n위험 단계:"
    assert "(없음)" in build_prompt("지시", [], "이번 말")


def test_missing_model_returns_none() -> None:
    classifier = LocalCrisisClassifier("없는/모델-이름", "/없는/경로.txt")
    assert classifier.classify([], "아무 말") is None
