"""WebRTC 오퍼 주소: 음성이 꺼져 있으면 503."""

from fastapi.testclient import TestClient

from app.main import create_app


def test_offer_requires_voice_enabled() -> None:
    client = TestClient(create_app())
    response = client.post("/sessions/offer", json={"sdp": "v=0", "type": "offer"})
    assert response.status_code == 503
