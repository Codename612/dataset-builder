from fastapi.testclient import TestClient

from app import app
from builder import importer


def test_preview_includes_total(monkeypatch):
    monkeypatch.setattr(importer, "preview", lambda *a: [{"text": "x"}])
    monkeypatch.setattr(importer, "count_rows", lambda i: 57)
    res = TestClient(app).get("/api/preview?dataset_id=1")  # no database needed
    assert res.json() == {"rows": [{"text": "x"}], "total": 57}
