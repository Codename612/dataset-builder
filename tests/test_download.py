import csv
import io
import json

from fastapi.testclient import TestClient

from app import app
from builder import download

ROWS = [{"text": 'a, "b"\nc', "meta": {"k": 1}, "ok": True},
        {"text": "é", "ok": None, "extra": 2}]


def test_download(monkeypatch):
    monkeypatch.setattr(download, "load", lambda i: ("user/data", ROWS))
    client = TestClient(app)  # no "with", so no database needed

    res = client.get("/api/download?dataset_id=3&format=csv")
    assert 'filename="user_data_3.csv"' in res.headers["content-disposition"]
    parsed = list(csv.DictReader(io.StringIO(res.content.decode("utf-8-sig"))))
    assert parsed[0] == {"text": 'a, "b"\nc', "meta": '{"k": 1}', "ok": "true", "extra": ""}
    assert parsed[1]["text"] == "é" and parsed[1]["ok"] == ""

    res = client.get("/api/download?dataset_id=3&format=json")
    assert json.loads(res.content) == ROWS

    assert client.get("/api/download?dataset_id=3&format=xml").status_code == 422


def test_download_missing(monkeypatch):
    monkeypatch.setattr(download, "load", lambda i: (None, []))
    assert TestClient(app).get("/api/download?dataset_id=9").status_code == 404
