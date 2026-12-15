"""Optional vector index (sentence-transformers + ChromaDB). Everything here may be unavailable."""
import logging

from ..config import settings

log = logging.getLogger(__name__)
_state = {"model": None, "client": None, "failed": False}


def vectors_available() -> bool:
    if not settings.use_vectors or _state["failed"]:
        return False
    try:
        import chromadb  # noqa: F401
        import sentence_transformers  # noqa: F401
        return True
    except Exception:
        _state["failed"] = True
        log.info("Vector search disabled (chromadb / sentence-transformers not installed).")
        return False


def _model():
    if _state["model"] is None:
        from sentence_transformers import SentenceTransformer
        _state["model"] = SentenceTransformer(settings.embedding_model)
    return _state["model"]


def _client():
    if _state["client"] is None:
        import chromadb
        _state["client"] = chromadb.PersistentClient(path=str(settings.index_dir / "chroma"))
    return _state["client"]


def _name(repo_id: str) -> str:
    return f"repo_{repo_id}"


def index_chunks(repo_id: str, chunks: list[dict]) -> bool:
    """Returns True if the vector index was built."""
    if not chunks or not vectors_available():
        return False
    try:
        client = _client()
        try:
            client.delete_collection(_name(repo_id))  # re-indexing must not collide on ids
        except Exception:
            pass
        col = client.get_or_create_collection(_name(repo_id), metadata={"hnsw:space": "cosine"})
        model = _model()
        for i in range(0, len(chunks), 128):
            batch = chunks[i:i + 128]
            col.add(
                ids=[f"{repo_id}:{i + j}" for j in range(len(batch))],
                documents=[c["text"] for c in batch],
                embeddings=model.encode(
                    [c["text"] for c in batch],
                    batch_size=64,
                    show_progress_bar=False,
                ).tolist(),
                metadatas=[{"i": i + j, "path": c["path"], "symbol": c["symbol"],
                            "start_line": c["start_line"], "end_line": c["end_line"]} for j, c in enumerate(batch)],
            )
        return True
    except Exception as exc:
        log.warning("Vector indexing failed, keyword search will be used: %s", exc)
        return False


def vector_search(repo_id: str, question: str, k: int = 10) -> list[dict]:
    """Return [{"i": chunk_index, "distance": float}]."""
    if not vectors_available():
        return []
    try:
        col = _client().get_collection(_name(repo_id))
        r = col.query(query_embeddings=_model().encode([question]).tolist(), n_results=k)
        return [{"i": m["i"], "distance": d} for m, d in zip(r["metadatas"][0], r["distances"][0])]
    except Exception as exc:
        log.info("Vector search unavailable for %s: %s", repo_id, exc)
        return []
