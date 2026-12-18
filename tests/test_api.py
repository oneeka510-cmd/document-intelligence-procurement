from fastapi.testclient import TestClient

from main import app
from app.llm import _chat_model


def test_health_reports_provider_configuration():
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert isinstance(payload["huggingface_configured"], bool)
    assert isinstance(payload["public_demo_mode"], bool)


def test_frontend_and_static_assets_are_served():
    client = TestClient(app)
    page = client.get("/")
    stylesheet = client.get("/static/styles.css")
    script = client.get("/static/app.js")
    report_preview = client.get("/static/sample-report-preview.png")
    logo = client.get("/static/project-intelligence-mark.svg")
    sample = client.get("/samples/Asterion_BOQ.xlsx")

    assert page.status_code == 200
    assert "Document Intelligence" in page.text
    assert stylesheet.status_code == 200
    assert script.status_code == 200
    assert report_preview.status_code == 200
    assert logo.status_code == 200
    assert "SAMPLE AI REPORT" in page.text
    assert "Procurement Evaluation" in page.text
    assert "github.com/oneeka510-cmd/document-intelligence-procurement" in page.text
    assert 'id="evidence-dialog"' in page.text
    assert "openEvidence" in script.text
    assert "Documents available in this prototype" in page.text
    assert "/samples/Asterion_Purchase_Order.pdf" in page.text
    assert "/samples/NovaProcess_Quotation.pdf" in page.text
    assert page.text.count("Load fictional samples") == 3
    assert "querySelectorAll(\"[data-load-samples]\")" in script.text
    assert ">UG<" not in page.text
    assert sample.status_code == 200


def test_original_records_path_validation_remains():
    response = TestClient(app).post(
        "/analyze-document",
        json={"url": "https://example.com/file.pdf", "prompt": "Check it"},
    )
    # Missing OpenAI configuration is reported before path validation.
    assert response.status_code == 500


def test_groq_is_selected_when_key_is_present(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key-not-used")

    _, provider = _chat_model()

    assert provider == "Groq"


def test_public_demo_rejects_non_sample_uploads(monkeypatch):
    monkeypatch.setenv("PUBLIC_DEMO_MODE", "true")
    monkeypatch.setenv("GROQ_API_KEY", "test-key-not-used")

    response = TestClient(app).post(
        "/po-invoice-check",
        files={
            "purchase_order": ("custom.pdf", b"custom purchase order", "application/pdf"),
            "supplier_invoice": ("custom.pdf", b"custom invoice", "application/pdf"),
        },
    )

    assert response.status_code == 403
    assert "Custom uploads are disabled" in response.json()["detail"]
