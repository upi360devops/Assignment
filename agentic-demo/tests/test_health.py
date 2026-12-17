from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["x-request-id"]


def test_index() -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert "Agentic Software Engineering Demo" in response.text
    assert "System Ready" in response.text
    assert 'id="scenario"' in response.text
    assert "Greenfield" in response.text
    assert "Brownfield" in response.text
    assert "Ambiguous" in response.text
    assert 'id="requirement"' in response.text
    assert 'id="implementation-mode"' not in response.text
    assert "Implementation mode" not in response.text
    assert "AI Reasoning · Code Generation" in response.text
    assert "Run Analysis" in response.text
    assert "Workflow Progress &amp; Activity" in response.text
    assert 'id="workflow-timeline"' in response.text
    assert 'id="activity-log"' in response.text
    assert 'id="detail-modal"' in response.text
    assert 'id="review-content"' in response.text
    assert "Approve Plan" in response.text
    assert "/api/workflows" in response.text
    assert "Engineering Review Document" in response.text
    assert 'class="review-content markdown-preview"' in response.text
    assert "Open Preview" in response.text
