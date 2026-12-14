"""End-to-end API test: upload a ZIP, wait for analysis, query every endpoint."""
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from tests.sample_repo import make_zip


def _upload(client):
    r = client.post("/api/repositories/upload", files={"file": ("sample.zip", make_zip(), "application/zip")})
    assert r.status_code == 202
    return r.json()["id"]


def test_full_flow():
    with TestClient(app) as client:
        rid = _upload(client)  # TestClient runs the background job before returning
        # Temporary ZIP must be deleted after successful extraction.
        assert not (settings.repos_dir / f"{rid}.zip").exists()
        st = client.get(f"/api/repositories/{rid}/status").json()
        assert st["status"] == "done", st

        base = f"/api/repositories/{rid}"
        ov = client.get(f"{base}/overview").json()
        assert "## " in ov["overview"] and ov["entry_points"][0]["path"] == "app/main.py"

        files = client.get(f"{base}/files").json()
        assert any(f["path"] == "app/auth.py" for f in files)

        g = client.get(f"{base}/graph").json()
        assert {"source": "app/main.py", "target": "app/auth.py"} in g["edges"]

        order = client.get(f"{base}/reading-order").json()["order"]
        assert order[0]["path"] == "app/main.py"

        f = client.get(f"{base}/file", params={"path": "app/auth.py"}).json()
        assert "def login" in f["content"] and "app/main.py" in f["imported_by"]

        syms = client.get(f"{base}/symbols", params={"path": "app/models.py"}).json()
        assert {"User", "greet"} <= {s["name"] for s in syms}

        chat = client.post(f"{base}/chat", json={"question": "where is the database connection opened?"}).json()
        assert chat["references"][0]["path"] == "app/db.py"
        assert client.post(f"{base}/chat", json={"question": "quantum chromodynamics lattice"}).json()["references"] == []
        assert len(client.get(f"{base}/chat").json()) == 2


def test_validation_and_security():
    with TestClient(app) as client:
        assert client.post("/api/repositories/github", json={"url": "https://evil.com/a/b"}).status_code == 422
        assert client.post("/api/repositories/upload", files={"file": ("x.txt", b"hi")}).status_code == 422
        assert client.post("/api/repositories/upload", files={"file": ("x.zip", b"nope")}).status_code == 422
        assert client.get("/api/repositories/nope/status").status_code == 404
        rid = _upload(client)
        r = client.get(f"/api/repositories/{rid}/file", params={"path": "../../etc/passwd"})
        assert r.status_code == 404
