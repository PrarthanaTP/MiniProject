"""Regression tests for retrieval classification and ranking (BUG-001)."""
import pytest

from app.config import settings
from app.rag.chunker import chunk_file, save_chunks
from app.rag.retriever import NOT_FOUND, answer_question, forget, retrieve


def _index_repo(repo_id: str, files: list[tuple[str, str | None, str, list[dict]]]) -> None:
    chunks = []
    for path, language, text, symbols in files:
        chunks.extend(chunk_file(path, language, text, symbols))
    save_chunks(settings.index_dir, repo_id, chunks)
    forget(repo_id)


@pytest.fixture
def sample_doc_repo():
    repo_id = "test-retriever-docs"
    _index_repo(
        repo_id,
        [
            (
                "README.md",
                None,
                "# Project README\n\nThis documentation explains how to install and use the project.\n",
                [],
            ),
            (
                "docs/guide.md",
                None,
                "# User Guide\n\nDocumentation for configuration and setup.\n",
                [],
            ),
            (
                "src/auth.py",
                "python",
                (
                    "def login(username, password):\n"
                    "    \"\"\"Verify the user's password against stored credentials.\"\"\"\n"
                    "    # See documentation for password hashing notes.\n"
                    "    return bool(username and password)\n"
                ),
                [{"name": "login", "kind": "function", "start_line": 1, "end_line": 4}],
            ),
            (
                "src/core.py",
                "python",
                (
                    "def parse_command(args):\n"
                    "    \"\"\"Parse CLI arguments into a command.\"\"\"\n"
                    "    return args\n\n"
                    "def invoke_command(cmd):\n"
                    "    \"\"\"Execute the command workflow callback.\"\"\"\n"
                    "    return cmd\n"
                ),
                [
                    {"name": "parse_command", "kind": "function", "start_line": 1, "end_line": 3},
                    {"name": "invoke_command", "kind": "function", "start_line": 5, "end_line": 7},
                ],
            ),
            (
                "tests/test_core.py",
                "python",
                "def test_invoke_command():\n    assert True\n",
                [{"name": "test_invoke_command", "kind": "function", "start_line": 1, "end_line": 2}],
            ),
        ],
    )
    yield repo_id
    forget(repo_id)


def test_documentation_question_with_docs(sample_doc_repo):
    hits = retrieve(sample_doc_repo, "Is there any documentation?")
    assert hits
    assert hits[0]["path"] in {"README.md", "docs/guide.md"}

    res = answer_question(sample_doc_repo, "Is there any documentation?")
    assert res["mode"] == "extractive"
    assert any(ref["path"] in {"README.md", "docs/guide.md"} for ref in res["references"])


def test_readme_question_with_readme(sample_doc_repo):
    hits = retrieve(sample_doc_repo, "Does this repository contain a README?")
    assert hits
    assert hits[0]["path"] == "README.md"

    res = answer_question(sample_doc_repo, "Does this repository contain a README?")
    assert res["mode"] == "extractive"
    assert res["references"][0]["path"] == "README.md"


def test_normal_function_question(sample_doc_repo):
    hits = retrieve(sample_doc_repo, "How does login verify the user's password?")
    assert hits
    assert hits[0]["path"] == "src/auth.py"
    assert hits[0]["symbol"] == "login"

    res = answer_question(sample_doc_repo, "How does login verify the user's password?")
    assert res["mode"] == "extractive"
    assert res["references"][0]["path"] == "src/auth.py"


def test_workflow_question(sample_doc_repo):
    hits = retrieve(sample_doc_repo, "Trace the execution flow when invoking a command")
    assert hits
    assert hits[0]["path"] == "src/core.py"
    assert hits[0]["symbol"] in {"parse_command", "invoke_command"}

    res = answer_question(sample_doc_repo, "What is the workflow for command invocation?")
    assert res["mode"] == "extractive"
    assert any(ref["path"] == "src/core.py" for ref in res["references"])


def test_documentation_question_without_readme():
    repo_without_docs = "test-retriever-no-docs"
    _index_repo(
        repo_without_docs,
        [
            (
                "src/math_utils.py",
                "python",
                "def add(a, b):\n    return a + b\n",
                [{"name": "add", "kind": "function", "start_line": 1, "end_line": 2}],
            ),
        ],
    )
    try:
        assert retrieve(repo_without_docs, "Is there any documentation?") == []
        res = answer_question(repo_without_docs, "Does this repository contain a README?")
        assert res == {"answer": NOT_FOUND, "references": [], "mode": "none"}
    finally:
        forget(repo_without_docs)

    # Even when a source file mentions "documentation" with no README/docs present,
    # documentation_query must not crash with NameError on `symbol`.
    repo_mentioning_docs = "test-retriever-no-readme-mention"
    _index_repo(
        repo_mentioning_docs,
        [
            (
                "src/service.py",
                "python",
                "def run():\n    \"\"\"Placeholder documentation note.\"\"\"\n    return 1\n",
                [{"name": "run", "kind": "function", "start_line": 1, "end_line": 3}],
            ),
        ],
    )
    try:
        hits = retrieve(repo_mentioning_docs, "Is there any documentation?")
        assert hits
        assert hits[0]["path"] == "src/service.py"
        res = answer_question(repo_mentioning_docs, "Is there any documentation?")
        assert res["mode"] == "extractive"
        assert res["references"][0]["path"] == "src/service.py"
    finally:
        forget(repo_mentioning_docs)
