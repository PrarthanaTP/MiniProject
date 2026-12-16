"""Regression tests for documentation retrieval and query classification."""
import pytest

from app.analyzer.language_detector import detect
from app.analyzer.scanner import CODE_LANGS, is_doc_path, scan
from app.config import settings
from app.rag.chunker import chunk_file, save_chunks
from app.rag.retriever import MISSING_DOCS, NOT_FOUND, answer_question, forget, retrieve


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
                "markdown",
                "# Project Overview\n\nSetup steps and usage notes for developers.\n",
                [],
            ),
            (
                "docs/guide.md",
                "markdown",
                "# User Guide\n\nConfiguration options and troubleshooting tips.\n",
                [],
            ),
            (
                "src/auth.py",
                "python",
                (
                    "def login(username, password):\n"
                    "    \"\"\"Verify the user's password against stored credentials.\"\"\"\n"
                    "    # Available repository helper for authentication.\n"
                    "    return bool(username and password)\n"
                ),
                [{"name": "login", "kind": "function", "start_line": 1, "end_line": 4}],
            ),
            (
                "src/retriever_notes.py",
                "python",
                (
                    "def explain_available_repository_documentation():\n"
                    "    \"\"\"Contains the words documentation, available, repository, explain.\"\"\"\n"
                    "    return 'any'\n"
                ),
                [
                    {
                        "name": "explain_available_repository_documentation",
                        "kind": "function",
                        "start_line": 1,
                        "end_line": 3,
                    }
                ],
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


def test_documentation_question_when_readme_lacks_word_documentation(sample_doc_repo):
    hits = retrieve(sample_doc_repo, "Is there any documentation?")
    assert hits
    assert hits[0]["path"] == "README.md"
    assert all(is_doc_path(h["path"]) for h in hits)

    res = answer_question(sample_doc_repo, "Is there any documentation?")
    assert res["mode"] == "extractive"
    assert res["references"][0]["path"] == "README.md"
    assert all(is_doc_path(ref["path"]) for ref in res["references"])


def test_explain_documentation_available_in_repository(sample_doc_repo):
    hits = retrieve(sample_doc_repo, "Explain the documentation available in this repository.")
    assert hits
    assert hits[0]["path"] == "README.md"
    assert {h["path"] for h in hits} <= {"README.md", "docs/guide.md"}

    res = answer_question(sample_doc_repo, "Explain the documentation available in this repository.")
    assert res["mode"] == "extractive"
    assert res["references"][0]["path"] == "README.md"
    assert all(is_doc_path(ref["path"]) for ref in res["references"])


def test_where_is_readme_question(sample_doc_repo):
    hits = retrieve(sample_doc_repo, "Where is the README file?")
    assert hits
    assert hits[0]["path"] == "README.md"

    res = answer_question(sample_doc_repo, "Where is the README file?")
    assert res["mode"] == "extractive"
    assert res["references"][0]["path"] == "README.md"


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


def test_documentation_question_without_readme_and_with_includes_any():
    repo_without_docs = "test-retriever-no-docs"
    _index_repo(
        repo_without_docs,
        [
            (
                "src/lib/assistant.js",
                "javascript",
                (
                    "export function includesAny(text, words) {\n"
                    "  return words.some((w) => text.includes(w));\n"
                    "}\n"
                ),
                [{"name": "includesAny", "kind": "function", "start_line": 1, "end_line": 3}],
            ),
            (
                "src/service.py",
                "python",
                "def run():\n    \"\"\"Placeholder documentation note for any caller.\"\"\"\n    return 1\n",
                [{"name": "run", "kind": "function", "start_line": 1, "end_line": 3}],
            ),
        ],
    )
    try:
        assert retrieve(repo_without_docs, "Is there any documentation?") == []
        assert retrieve(repo_without_docs, "Explain the documentation available in this repository.") == []

        res = answer_question(repo_without_docs, "Is there any documentation?")
        assert res == {"answer": MISSING_DOCS, "references": [], "mode": "none"}

        res_readme = answer_question(repo_without_docs, "Does this repository contain a README?")
        assert res_readme == {"answer": MISSING_DOCS, "references": [], "mode": "none"}

        # Normal non-doc question in the same repo still returns NOT_FOUND when unrelated
        unrelated = answer_question(repo_without_docs, "quantum chromodynamics lattice")
        assert unrelated == {"answer": NOT_FOUND, "references": [], "mode": "none"}
    finally:
        forget(repo_without_docs)


def test_documentation_question_with_llm_missing_docs_skips_llm(monkeypatch):
    repo_without_docs = "test-retriever-llm-no-docs"
    _index_repo(
        repo_without_docs,
        [
            (
                "src/lib/assistant.js",
                "javascript",
                "export function includesAny(a, b) { return true; }\n",
                [{"name": "includesAny", "kind": "function", "start_line": 1, "end_line": 1}],
            ),
        ],
    )
    called = []
    monkeypatch.setattr("app.rag.retriever.llm_available", lambda: True)
    monkeypatch.setattr("app.rag.retriever.complete", lambda *args, **kwargs: called.append(args) or "should not run")
    try:
        res = answer_question(repo_without_docs, "Is there any documentation?")
        assert res == {"answer": MISSING_DOCS, "references": [], "mode": "none"}
        assert called == []
    finally:
        forget(repo_without_docs)


@pytest.mark.parametrize("readme_name", ["README", "README.txt", "README.rst"])
def test_readme_variants_scanned_indexed_and_not_counted_as_languages(tmp_path, readme_name):
    (tmp_path / readme_name).write_text("Project summary and quickstart instructions.\n", encoding="utf-8")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "usage.md").write_text("# Usage\n\nRun the app.\n", encoding="utf-8")
    (tmp_path / "app.py").write_text("def main():\n    return 1\n", encoding="utf-8")

    scanned = scan(tmp_path)
    assert readme_name in scanned["texts"]
    assert "docs/usage.md" in scanned["texts"]

    tech = detect(scanned["files"], scanned["texts"])
    assert [lang["name"] for lang in tech["languages"]] == ["python"]
    assert tech["languages"][0]["files"] == 1
    assert tech["languages"][0]["lines"] == 2
    assert tech["languages"][0]["percent"] == 100.0

    chunks = []
    for f in scanned["files"]:
        if f["path"] in scanned["texts"] and (
            f["language"] in CODE_LANGS or f["language"] == "markdown" or is_doc_path(f["path"])
        ):
            chunks.extend(chunk_file(f["path"], f["language"], scanned["texts"][f["path"]], []))

    repo_id = f"test-readme-variant-{readme_name.replace('.', '-')}"
    save_chunks(settings.index_dir, repo_id, chunks)
    forget(repo_id)
    try:
        hits = retrieve(repo_id, "Is there any documentation?")
        assert hits
        assert hits[0]["path"] == readme_name
        assert {h["path"] for h in hits} == {readme_name, "docs/usage.md"}

        res = answer_question(repo_id, "Where is the README file?")
        assert res["mode"] == "extractive"
        assert res["references"][0]["path"] == readme_name
    finally:
        forget(repo_id)


def test_database_question_prioritizes_database_implementation_files():
    repo_id = "test-retriever-database"

    _index_repo(
        repo_id,
        [
            (
                "backend/database.py",
                "python",
                (
                    "from sqlalchemy import create_engine\n"
                    "DATABASE_URL = 'sqlite:///app.db'\n"
                    "engine = create_engine(DATABASE_URL)\n"
                    "def get_database_session():\n"
                    "    return engine.connect()\n"
                ),
                [
                    {
                        "name": "get_database_session",
                        "kind": "function",
                        "start_line": 4,
                        "end_line": 5,
                    }
                ],
            ),
            (
                "backend/models.py",
                "python",
                (
                    "from sqlalchemy import Column, Integer, String\n"
                    "from sqlalchemy.orm import declarative_base\n"
                    "Base = declarative_base()\n"
                    "class User(Base):\n"
                    "    __tablename__ = 'users'\n"
                    "    id = Column(Integer, primary_key=True)\n"
                    "    name = Column(String)\n"
                ),
                [
                    {
                        "name": "User",
                        "kind": "class",
                        "start_line": 4,
                        "end_line": 7,
                    }
                ],
            ),
            (
                "frontend/src/components/ChatInterface.jsx",
                "javascript",
                (
                    "export function ChatInterface() {\n"
                    "  // Displays database information received from the API.\n"
                    "  return <div>Database dashboard</div>;\n"
                    "}\n"
                ),
                [
                    {
                        "name": "ChatInterface",
                        "kind": "function",
                        "start_line": 1,
                        "end_line": 4,
                    }
                ],
            ),
        ],
    )

    try:
        hits = retrieve(repo_id, "Which files handle the database?")

        assert hits
        retrieved_paths = {hit["path"] for hit in hits}

        assert "backend/database.py" in retrieved_paths
        assert "backend/models.py" in retrieved_paths
        assert hits[0]["path"] in {
            "backend/database.py",
            "backend/models.py",
        }
    finally:
        forget(repo_id)


def test_database_question_prioritizes_chromadb_implementation():
    repo_id = "test-retriever-chromadb"

    _index_repo(
        repo_id,
        [
            (
                "backend/core/embeddings.py",
                "python",
                (
                    "import chromadb\n"
                    "class EmbeddingEngine:\n"
                    "    def __init__(self, persist_directory):\n"
                    "        self.client = chromadb.PersistentClient("
                    "path=persist_directory)\n"
                    "    def embed_repository(self, documents):\n"
                    "        self.collection.add(documents=documents)\n"
                    "    def search(self, query):\n"
                    "        return self.collection.query(query_texts=[query])\n"
                ),
                [
                    {
                        "name": "EmbeddingEngine",
                        "kind": "class",
                        "start_line": 2,
                        "end_line": 9,
                    }
                ],
            ),
            (
                "README.md",
                "markdown",
                "The project uses a database to store repository information.",
                [],
            ),
        ],
    )

    try:
        hits = retrieve(repo_id, "Which files handle the database?")

        assert hits
        assert hits[0]["path"] == "backend/core/embeddings.py"
    finally:
        forget(repo_id)

def test_database_question_retrieves_storage_and_supporting_files():
    repo_id = "test-retriever-database-support"

    _index_repo(
        repo_id,
        [
            (
                "backend/core/embeddings.py",
                "python",
                (
                    "import chromadb\n"
                    "class EmbeddingEngine:\n"
                    "    def __init__(self, persist_directory):\n"
                    "        self.client = chromadb.PersistentClient("
                    "path=persist_directory)\n"
                    "    def embed_repository(self, documents):\n"
                    "        self.collection.add(documents=documents)\n"
                    "    def search(self, query):\n"
                    "        return self.collection.query(query_texts=[query])\n"
                ),
                [{"name": "EmbeddingEngine", "kind": "class",
                  "start_line": 2, "end_line": 8}],
            ),
            (
                "backend/api/routes.py",
                "python",
                (
                    "import json\n"
                    "def _save_sessions(sessions):\n"
                    "    with open('data/.sessions.json', 'w') as file:\n"
                    "        json.dump(sessions, file)\n"
                    "def _load_sessions():\n"
                    "    with open('data/.sessions.json') as file:\n"
                    "        return json.load(file)\n"
                ),
                [
                    {"name": "_save_sessions", "kind": "function",
                     "start_line": 2, "end_line": 4},
                    {"name": "_load_sessions", "kind": "function",
                     "start_line": 5, "end_line": 7},
                ],
            ),
            (
                "backend/agents/rag_agent.py",
                "python",
                (
                    "class RAGAgent:\n"
                    "    def __init__(self, embedding_engine):\n"
                    "        self.embedding_engine = embedding_engine\n"
                    "    def execute(self, repo_id, question):\n"
                    "        return self.embedding_engine.search(repo_id, question)\n"
                ),
                [{"name": "RAGAgent", "kind": "class",
                  "start_line": 1, "end_line": 5}],
            ),
            (
                "frontend/src/components/ChatInterface.jsx",
                "javascript",
                (
                    "export function ChatInterface() {\n"
                    "    return <div>Database dashboard</div>;\n"
                    "}\n"
                ),
                [{"name": "ChatInterface", "kind": "function",
                  "start_line": 1, "end_line": 3}],
            ),
        ],
    )

    try:
        hits = retrieve(repo_id, "Which files handle the database?")
        retrieved_paths = {hit["path"] for hit in hits}

        assert "backend/core/embeddings.py" in retrieved_paths
        assert "backend/api/routes.py" in retrieved_paths
        assert "backend/agents/rag_agent.py" in retrieved_paths

        assert "frontend/src/components/ChatInterface.jsx" not in retrieved_paths
    finally:
        forget(repo_id)


def test_flowchart_prioritizes_named_function(sample_doc_repo):
    hits = retrieve(
        sample_doc_repo,
        "Generate a flowchart for the login function",
    )

    assert hits
    assert any(
        hit["path"] == "src/auth.py" and hit["symbol"] == "login"
        for hit in hits
    )


def test_flowchart_prioritizes_requested_functions(sample_doc_repo):
    hits = retrieve(
        sample_doc_repo,
        "Generate a flowchart showing the login function",
    )

    assert hits
    assert hits[0]["symbol"] == "login"
