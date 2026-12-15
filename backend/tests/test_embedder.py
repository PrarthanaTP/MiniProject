import pytest

from app.rag import embedder


@pytest.fixture(autouse=True)
def reset_embedder_state():
    """Prevent cached state from leaking between tests."""
    original = embedder._state.copy()
    embedder._state.update(
        {
            "model": None,
            "client": None,
            "failed": False,
        }
    )

    yield

    embedder._state.update(original)


def test_vectors_disabled_by_config(monkeypatch):
    monkeypatch.setattr(embedder.settings, "use_vectors", False)

    assert embedder.vectors_available() is False


def test_vectors_unavailable_when_import_fails(monkeypatch):
    monkeypatch.setattr(embedder.settings, "use_vectors", True)

    def fail_import(name, *args, **kwargs):
        if name in ("chromadb", "sentence_transformers"):
            raise ImportError("Simulated missing dependency")
        return original_import(name, *args, **kwargs)

    import builtins

    original_import = builtins.__import__

    monkeypatch.setattr(builtins, "__import__", fail_import)

    assert embedder.vectors_available() is False
    assert embedder._state["failed"] is True


def test_index_chunks_returns_false_for_empty_chunks(monkeypatch):
    monkeypatch.setattr(embedder.settings, "use_vectors", True)

    assert embedder.index_chunks("test-repo", []) is False


def test_index_chunks_returns_false_when_vectors_unavailable(monkeypatch):
    monkeypatch.setattr(embedder, "vectors_available", lambda: False)

    chunks = [
        {
            "text": "sample",
            "path": "main.py",
            "symbol": "main",
            "start_line": 1,
            "end_line": 2,
        }
    ]

    assert embedder.index_chunks("test-repo", chunks) is False


def test_index_chunks_success(monkeypatch):
    monkeypatch.setattr(embedder, "vectors_available", lambda: True)

    calls = {}

    class FakeModel:
        def encode(self, texts):
            calls["texts"] = texts
            return FakeEmbeddings(len(texts))

    class FakeEmbeddings:
        def __init__(self, count):
            self.count = count

        def tolist(self):
            return [[0.1, 0.2, 0.3] for _ in range(self.count)]

    class FakeCollection:
        def add(self, **kwargs):
            calls["add"] = kwargs

    class FakeClient:
        def delete_collection(self, name):
            calls["deleted"] = name

        def get_or_create_collection(self, name, metadata):
            calls["collection"] = name
            calls["metadata"] = metadata
            return FakeCollection()

    monkeypatch.setattr(embedder, "_client", lambda: FakeClient())
    monkeypatch.setattr(embedder, "_model", lambda: FakeModel())

    chunks = [
        {
            "text": "FastAPI application",
            "path": "app/main.py",
            "symbol": "app",
            "start_line": 1,
            "end_line": 5,
        },
        {
            "text": "Database connection",
            "path": "app/db.py",
            "symbol": "connect",
            "start_line": 2,
            "end_line": 8,
        },
    ]

    result = embedder.index_chunks("test-repo", chunks)

    assert result is True
    assert calls["deleted"] == "repo_test-repo"
    assert calls["collection"] == "repo_test-repo"
    assert len(calls["add"]["ids"]) == 2
    assert calls["add"]["documents"] == [
        "FastAPI application",
        "Database connection",
    ]
    assert calls["add"]["metadatas"][0]["path"] == "app/main.py"
    assert calls["add"]["metadatas"][1]["path"] == "app/db.py"


def test_vector_search_success(monkeypatch):
    monkeypatch.setattr(embedder, "vectors_available", lambda: True)

    calls = {}

    class FakeModel:
        def encode(self, texts):
            calls["question"] = texts[0]
            return FakeEmbeddings()

    class FakeEmbeddings:
        def tolist(self):
            return [[0.1, 0.2, 0.3]]

    class FakeCollection:
        def query(self, **kwargs):
            calls["query"] = kwargs
            return {
                "metadatas": [
                    [
                        {"i": 3},
                        {"i": 7},
                    ]
                ],
                "distances": [[0.12, 0.25]],
            }

    class FakeClient:
        def get_collection(self, name):
            calls["collection"] = name
            return FakeCollection()

    monkeypatch.setattr(embedder, "_client", lambda: FakeClient())
    monkeypatch.setattr(embedder, "_model", lambda: FakeModel())

    result = embedder.vector_search(
        "test-repo",
        "Explain the project workflow",
        k=2,
    )

    assert calls["collection"] == "repo_test-repo"
    assert calls["question"] == "Explain the project workflow"
    assert calls["query"]["n_results"] == 2
    assert result == [
        {"i": 3, "distance": 0.12},
        {"i": 7, "distance": 0.25},
    ]


def test_real_chromadb_integration(monkeypatch, tmp_path):
    import chromadb

    monkeypatch.setattr(embedder.settings, "use_vectors", True)
    monkeypatch.setattr(embedder.settings, "data_dir", str(tmp_path))

    class FakeModel:
        def encode(self, texts):
            import numpy as np

            # Deterministic 3-dimensional embeddings for testing.
            vectors = []
            for text in texts:
                if "database" in text.lower():
                    vectors.append([1.0, 0.0, 0.0])
                else:
                    vectors.append([0.0, 1.0, 0.0])

            return np.array(vectors, dtype=float)

    monkeypatch.setattr(embedder, "_model", lambda: FakeModel())

    assert embedder.vectors_available() is True

    chunks = [
        {
            "text": "database connection and storage",
            "path": "app/db.py",
            "symbol": "connect",
            "start_line": 1,
            "end_line": 5,
        },
        {
            "text": "frontend user interface",
            "path": "frontend/App.jsx",
            "symbol": "App",
            "start_line": 1,
            "end_line": 8,
        },
    ]

    assert embedder.index_chunks("integration-test", chunks) is True

    results = embedder.vector_search(
        "integration-test",
        "database connection",
        k=2,
    )

    assert len(results) == 2
    assert results[0]["i"] == 0
    assert results[0]["distance"] < results[1]["distance"]

    # Confirm the actual persistent ChromaDB collection exists.
    client = chromadb.PersistentClient(path=str(tmp_path / "index" / "chroma"))
    collection = client.get_collection("repo_integration-test")

    assert collection.count() == 2
