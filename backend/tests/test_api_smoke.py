from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_endpoint():
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_documents_list_defaults_to_empty():
    response = client.get("/api/v1/documents")

    assert response.status_code == 200
    assert response.json() == []
