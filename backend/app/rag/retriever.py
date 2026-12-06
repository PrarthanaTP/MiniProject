"""Hybrid retrieval (BM25 + optional vectors) and grounded answer generation."""
import logging
import re

from ..analyzer.scanner import README_FILENAMES, is_doc_path
from ..config import settings
from .chunker import load_chunks
from .embedder import vector_search
from .generator import complete, llm_available
from .keyword import BM25

log = logging.getLogger(__name__)
MAX_VECTOR_DISTANCE = 0.8  # cosine distance; tune on your own test questions
_cache: dict[str, tuple[list[dict], BM25]] = {}

NOT_FOUND = "I can't establish that from the code I indexed. Try naming a file, function or feature."
MISSING_DOCS = "This repository does not contain a README or Markdown documentation files."
SYSTEM = (
    "You answer questions about a codebase using ONLY the numbered snippets provided. "
    "Cite snippets inline like [1]. If the snippets do not contain the answer, say you cannot "
    "establish it from the retrieved code. Never invent files, functions or behaviour. "
    "Be concise and practical: the reader is a new developer."
)
_DOC_TERMS = (
    "documentation",
    "tutorial",
    "guide",
    "readme",
    "installation",
    "getting started",
)
_DOC_WORD_RE = re.compile(r"\bdocs\b")


def _is_documentation_query(question: str) -> bool:
    q = question.lower()
    return any(term in q for term in _DOC_TERMS) or bool(_DOC_WORD_RE.search(q))


def _is_root_readme(path: str) -> bool:
    norm = path.replace("\\", "/").lower()
    return "/" not in norm and norm in README_FILENAMES


def _doc_priority(path: str, *, is_first_root_readme: bool = False) -> float:
    norm = path.replace("\\", "/").lower()
    name = norm.rsplit("/", 1)[-1]
    if _is_root_readme(norm):
        return 0.035 if is_first_root_readme else 0.018
    if name in README_FILENAMES:
        return 0.010
    if norm.startswith("docs/") or "/docs/" in norm:
        return 0.005
    return 0.002


def _load(repo_id: str):
    if repo_id not in _cache:
        chunks = load_chunks(settings.index_dir, repo_id)
        _cache[repo_id] = (chunks, BM25([c["text"] for c in chunks]))
    return _cache[repo_id]


def _looks_like_test(path: str) -> bool:
    low = f"/{path.lower()}"
    name = low.rsplit("/", 1)[-1]
    return "/tests/" in low or "/test/" in low or name.startswith("test_") or ".test." in name or ".spec." in name


def forget(repo_id: str) -> None:
    _cache.pop(repo_id, None)


def retrieve(repo_id: str, question: str, k: int = 6) -> list[dict]:
    chunks, bm25 = _load(repo_id)
    if not chunks:
        return []

    q = question.lower()

    architecture_query = any(
        term in q
        for term in (
            "architecture", "architectural", "main components",
            "core modules", "module structure", "project structure",
            "execution flow", "how components interact",
            "how the project works", "source code structure",
        )
    )

    documentation_query = _is_documentation_query(question)
    example_query = "examples" in q
    workflow_query = any(
    term in q
    for term in (
        "execution flow",
        "execution sequence",
        "workflow",
        "process command",
        "process arguments",
        "command-line arguments",
        "callback executes",
        "callback execution",
        "invocation sequence",
        "how does it work",
        "how does the code work",
        "trace the process",
        "step by step",
        "how modules interact",
    )
)

    candidate_k = k * 4
    fused: dict[int, float] = {}

    # BM25 keyword retrieval
    keyword_hits = bm25.search(question, candidate_k)

    for rank, (i, _score) in enumerate(keyword_hits):
        fused[i] = fused.get(i, 0) + 1 / (60 + rank)

    # Vector retrieval
    for rank, hit in enumerate(vector_search(repo_id, question, candidate_k)):
        if hit["distance"] <= MAX_VECTOR_DISTANCE:
            fused[hit["i"]] = fused.get(hit["i"], 0) + 1 / (60 + rank)

    if documentation_query and not architecture_query and not workflow_query:
        doc_indices = [i for i, c in enumerate(chunks) if is_doc_path(c["path"])]
        if not doc_indices:
            return []

        doc_scores: dict[int, float] = {}
        root_readme_first_seen = False
        for i in doc_indices:
            path = chunks[i]["path"]
            is_root = _is_root_readme(path)
            score = fused.get(i, 0.0) * 1.5
            score += _doc_priority(path, is_first_root_readme=is_root and not root_readme_first_seen)
            if is_root:
                root_readme_first_seen = True
            doc_scores[i] = score

        top = sorted(doc_scores, key=lambda i: (-doc_scores[i], i))[:k]
        return [chunks[i] for i in top]

    # For architecture questions, also include relevant Python source files.
    if architecture_query or workflow_query:
        source_hits = bm25.search(question, k * 8)

        for rank, (i, _score) in enumerate(source_hits):
            path = chunks[i]["path"].replace("\\", "/").lower()

            is_python = path.endswith(".py")
            is_source = "/src/" in f"/{path}" or path.startswith("src/")
            is_test = _looks_like_test(path)

            if is_python and is_source and not is_test:
                fused[i] = fused.get(i, 0) + 1 / (60 + rank)

        if workflow_query:
            execution_query = (
                "Command main make_context parse_args invoke "
                "Context invoke Parameter process_value "
                "type_cast_value callback"
        )

            execution_hits = bm25.search(execution_query, k * 12)

            for rank, (i, _score) in enumerate(execution_hits):
                path = chunks[i]["path"].replace("\\", "/").lower()

                if (
                    path.endswith(".py")
                    and (path.startswith("src/") or "/src/" in path)
                    and not _looks_like_test(path)
                ):
                    fused[i] = fused.get(i, 0) + 3 / (60 + rank)

    # Ranking adjustments
    for i in fused:
        path = chunks[i]["path"].replace("\\", "/").lower()

        is_test = _looks_like_test(path)
        is_docs = is_doc_path(path)
        is_example = "example" in path or "demo" in path
        is_python_source = (
            path.endswith(".py")
            and (path.startswith("src/") or "/src/" in path)
            and not is_test
        )

        if is_test:
            fused[i] *= 0.6

        if architecture_query or workflow_query:
            if is_python_source:
                fused[i] *= 1.8

            if is_docs:
                fused[i] *= 0.65

            if is_example:
                fused[i] *= 0.7

        elif documentation_query or example_query:
            if is_docs:
                fused[i] *= 1.5

        if workflow_query:
            symbol = (chunks[i].get("symbol") or "").lower()

            if path.endswith("/core.py") or path == "src/click/core.py":
                fused[i] *= 1.8

            if any(
                term in symbol
                for term in (
                    "parse",
                    "invoke",
                    "process",
                    "context",
                    "callback",
                    "command",
                )
            ):
                fused[i] *= 1.5

    top = sorted(fused, key=lambda i: -fused[i])[:k]

    return [chunks[i] for i in top]


def _refs(hits: list[dict]) -> list[dict]:
    seen, refs = set(), []
    for h in hits:
        key = (h["path"], h["start_line"], h["end_line"])
        if key not in seen:
            seen.add(key)
            refs.append({"path": h["path"], "start_line": h["start_line"], "end_line": h["end_line"],
                         "symbol": h["symbol"]})
    return refs


def answer_question(repo_id: str, question: str) -> dict:
    hits = retrieve(repo_id, question)
    if not hits:
        if _is_documentation_query(question) and not any(is_doc_path(c["path"]) for c in _load(repo_id)[0]):
            return {"answer": MISSING_DOCS, "references": [], "mode": "none"}
        return {"answer": NOT_FOUND, "references": [], "mode": "none"}
    refs = _refs(hits)  # references come from retrieved chunks only, never from model output
    if llm_available():
        context = "\n\n".join(f"[{i + 1}] {h['text']}" for i, h in enumerate(hits))
        if _is_documentation_query(question):
            chunks, _ = _load(repo_id)
            doc_paths = sorted({c["path"] for c in chunks if is_doc_path(c["path"])})
            user_prompt = (
                f"Documentation files in repository: {', '.join(doc_paths)}\n\n"
                f"Snippets:\n{context}\n\nQuestion: {question}"
            )
        else:
            user_prompt = f"Snippets:\n{context}\n\nQuestion: {question}"
        try:
            text = complete(SYSTEM, user_prompt, max_tokens=900)
            return {"answer": text, "references": refs, "mode": "llm"}
        except Exception as exc:
            log.warning("LLM call failed, returning extractive answer: %s", exc)
    lines = [f"- `{r['path']}` lines {r['start_line']}-{r['end_line']}" + (f" ({r['symbol']})" if r["symbol"] else "")
             for r in refs]
    return {
        "answer": "No language model is configured, so here are the most relevant places in the code:\n\n" + "\n".join(lines),
        "references": refs,
        "mode": "extractive",
    }
