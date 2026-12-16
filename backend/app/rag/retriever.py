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
    "You answer questions about a codebase using the provided repository analysis context "
    "and numbered code snippets. "
    "Cite code snippets inline using references like [1]. "
    "Never invent files, functions, technologies or behaviour. "
    "If the available context does not establish an answer, clearly say so. "

    "For questions asking about the overall project workflow, complete application workflow, "
    "or how the project works, explain the complete end-to-end process in execution order. "
    "Cover the relevant stages such as repository ingestion, file scanning, parsing, "
    "technology detection, dependency analysis, indexing and chatbot response generation, "
    "but only when supported by the repository context. "
    "Explain how the important modules and files connect. "
    "Do not focus only on one algorithm, function, or individual feature. "

    "For questions about database files or database handling, identify all actual "
    "database implementation files first. Databases include relational databases, "
    "document databases, and persistent vector databases such as ChromaDB. "
    "Treat chromadb.PersistentClient() as database initialization, "
    "collection.add() as database storage, and collection.query() as database retrieval. "
    "Distinguish actual storage implementation from configuration files, API routes, "
    "retrieval services, and documentation. "
    "Explain each relevant file's responsibility using the provided snippets. "
    "Do not treat a README mention or a configuration variable alone as proof that "
    "a file implements database operations. Include supporting files only when their "
    "responsibility is established by the snippets. "

    "For questions about a specific feature or function, explain only that feature's workflow. "
    "Be concise, structured and practical: the reader is a new developer."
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


def _is_overall_workflow_query(question: str) -> bool:
    q = question.lower()

    overall_terms = (
        # General project workflow
        "workflow of this project",
        "project workflow",
        "application workflow",
        "overall workflow",
        "how this project works",
        "how the project works",
        "how does this project work",
        "end-to-end flow",
        "end to end flow",
        "complete workflow",
        "overall flow of the project",

        # Repository ingestion and upload
        "repository upload",
        "upload repository",
        "github repository",
        "github upload",
        "repository ingestion",
        "github ingestion",
        "load repository",
        "loading repository",
        "clone repository",
        "repository processing",

        # Processing pipeline
        "processing pipeline",
        "execution pipeline",
        "end-to-end pipeline",
        "end to end pipeline",
        "complete pipeline",
        "ingestion to analysis",
        "upload to analysis",
        "upload to processing",
        "repository analysis flow",

        # Source-code tracing for complete project workflows
        "complete source code workflow",
        "trace the complete project workflow",
        "trace the entire project workflow",
        "execution order of the project",
        "which function starts processing",
        "function that starts processing",
    )

    return any(term in q for term in overall_terms)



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


def _is_database_query(question: str) -> bool:
    q = question.lower()
    terms = (
        "database",
        "databases",
        "db connection",
        "database connection",
        "database schema",
        "database model",
        "sql query",
        "orm",
        "persistence",
        "data storage",
    )
    return any(term in q for term in terms) or bool(
        re.search(r"\b(db|sql)\b", q)
    )


def _database_relevance(chunk: dict) -> float:
    path = chunk["path"].replace("\\", "/").lower()
    name = path.rsplit("/", 1)[-1]
    content = chunk["text"].lower()

    score = 0.0

    # Database-related file and directory names.
    if name.startswith(("database.", "db.")):
        score += 0.35
    elif "/database/" in f"/{path}" or "/db/" in f"/{path}":
        score += 0.25

    # Model/schema filenames alone are not database evidence.
    # Require actual ORM or persistence indicators in the source.
    if name.startswith(("model.", "models.", "schema.", "schemas.")):
        orm_indicators = (
            "__tablename__",
            "declarative_base",
            "sqlalchemy",
            "django.db",
            "mongoose",
            "sequelize",
            "typeorm",
            "prisma",
            "peewee",
            "tortoise",
        )

        if any(term in content for term in orm_indicators):
            score += 0.22

    if any(term in path for term in ("migration", "persistence", "storage")):
        score += 0.15

    # Actual database implementation indicators.
    indicators = (
        # JSON-based persistence indicators
        ".sessions.json",
        "json.dump(",
        "json.load(",
        "json.dumps(",
        "json.loads(",

         # ChromaDB vector storage indicators
        "chromadb",
        "persistentclient",
        "collection.add",
        "collection.query",
        "embeddingengine",
        "persist_directory",
        "chroma_persist_dir",
        "create_engine",
        "sessionmaker",
        "declarative_base",
        "__tablename__",
        "base.metadata",
        "database_url",
        "sqlite",
        "postgresql",
        "psycopg",
        "pymysql",
        "mongodb",
        "mongoose",
        "prisma",
        "sequelize",
        "typeorm",
        "django.db",
        "db.session",
        "engine.connect",
        "cursor.execute",
        "session.add",
        "session.commit",
        "foreignkey",
        "relationship(",
    )

    score += sum(0.10 for term in indicators if term in content)

    # RAG agents that use the database/vector store are supporting files.
    if "/agents/" in f"/{path}" and any(
        term in content
        for term in (
            "ragagent",
            "embedding_engine.search",
            "embeddingengine.search",
        )
    ):
        score += 0.25

    return score


def forget(repo_id: str) -> None:
    _cache.pop(repo_id, None)

def _requested_function_names(question: str, chunks: list[dict]) -> set[str]:
    """Find function names explicitly mentioned in the question."""
    words = set(re.findall(r"\b[a-zA-Z_]\w*\b", question.lower()))

    return {
        symbol
        for chunk in chunks
        if (symbol := (chunk.get("symbol") or "").lower())
        and symbol in words
    }

def retrieve(repo_id: str, question: str, k: int = 6, analysis_context: dict | None = None) -> list[dict]:
    chunks, bm25 = _load(repo_id)
    if not chunks:
        return []

    q = question.lower()
    overall_workflow_query = _is_overall_workflow_query(question)

    if overall_workflow_query:
        k = max(k, 10)

    requested_functions = _requested_function_names(question, chunks)
    architecture_query = any(
    term in q
    for term in (
        "architecture",
        "architectural",
        "main components",
        "core modules",
        "module structure",
        "project structure",
        "execution flow",
        "how components interact",
        "how the project works",
        "source code structure",
        "actual implementation",
        "source code implementation",
        "complete workflow",
        "overall workflow",
        "execution order",
    )
)

    
    source_only_query = any(
        term in q
        for term in (
            "using only the actual source code",
            "using only source code",
            "actual source code",
            "source code only",
            "do not use readme",
            "do not use documentation",
            "without using readme",
            "without documentation",
            "actual implementation",
            "source code implementation",
        )
    )

    documentation_query = _is_documentation_query(question)
    database_query = _is_database_query(question)
    example_query = "examples" in q
    flowchart_query = _is_flowchart_request(question)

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

        	# Repository upload and ingestion
        	"upload repository",
        	"repository upload",
        	"github repository",
        	"github upload",
        	"repository ingestion",
        	"github ingestion",
        	"load repository",
        	"loading repository",
        	"clone repository",
        	"repository processing",

        	# Implementation tracing
        	"processing pipeline",
        	"execution pipeline",
        	"function that starts",
        	"which function",
        	"api endpoint",
        	"actual source code",
        	"source code workflow",
        	"from upload to",
        	"from ingestion to",
    	)
    )
    workflow_query = workflow_query or flowchart_query

    candidate_k = k * 4
    fused: dict[int, float] = {}

    # BM25 keyword retrieval
    keyword_hits = bm25.search(question, candidate_k)

    for rank, (i, _score) in enumerate(keyword_hits):
        fused[i] = fused.get(i, 0) + 1 / (60 + rank)

    # Prioritize files identified by the repository analysis
    # for questions about the complete project workflow.
    if overall_workflow_query and analysis_context:
        important_paths = []

        important_paths.extend(
            item["path"]
            for item in analysis_context.get("entry_points", [])
            if isinstance(item, dict) and item.get("path")
        )

        important_paths.extend(
            item["path"]
            for item in analysis_context.get("reading_order", [])
            if isinstance(item, dict) and item.get("path")
        )

        important_paths = {
            str(path).replace("\\", "/").lower()
            for path in important_paths
        }

        for i, chunk in enumerate(chunks):
            chunk_path = chunk["path"].replace("\\", "/").lower()

            if chunk_path in important_paths:
                fused[i] = fused.get(i, 0) + 0.08

            # Include the root README as useful project context.
            if _is_root_readme(chunk_path):
                fused[i] = fused.get(i, 0) + 0.06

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

   
     # Include relevant source files for architecture and workflow questions.
    if architecture_query or workflow_query or overall_workflow_query:
        source_hits = bm25.search(question, k * 8)

        code_extensions = (
            ".py", ".js", ".jsx", ".ts", ".tsx",
            ".java", ".c", ".cpp", ".h", ".hpp",
            ".go", ".rs", ".php", ".rb", ".cs",
        )

        # Identify files that have function-level chunks.
        files_with_symbols = {
            chunks[i]["path"].replace("\\", "/").lower()
            for i, _score in source_hits
            if chunks[i].get("symbol")
        }

        for rank, (i, _score) in enumerate(source_hits):
            chunk = chunks[i]
            path = chunk["path"].replace("\\", "/").lower()

            is_code_file = path.endswith(code_extensions)
            is_test = _looks_like_test(path)
            has_symbol = bool(chunk.get("symbol"))

            if is_code_file and not is_test:
                fused[i] = fused.get(i, 0) + 1 / (60 + rank)

            if workflow_query and not overall_workflow_query:
                if has_symbol:
                    fused[i] = fused.get(i, 0) + 0.20
                elif path in files_with_symbols:
                    # Avoid duplicate full-file chunks when function chunks exist.
                    fused[i] = fused.get(i, 0) * 0.10

    # Prioritize actual database implementation files.
    if database_query:
        database_scores = {
            i: _database_relevance(chunk)
            for i, chunk in enumerate(chunks)
        }

        relevant_database_chunks = {
            i: score
            for i, score in database_scores.items()
            if score > 0
        }

        if relevant_database_chunks:
            # Preserve existing retrieval candidates and boost database-related files.
            for i, score in relevant_database_chunks.items():
                fused[i] = fused.get(i, 0.0) + score

    # Ranking adjustments
    # Prioritize functions explicitly named in the question.
    if requested_functions:
        for i in fused:
            symbol = (chunks[i].get("symbol") or "").lower()

            if symbol and symbol in requested_functions:
                fused[i] *= 5.0

    for i in list(fused):
        path = chunks[i]["path"].replace("\\", "/").lower()

        is_test = _looks_like_test(path)
        is_docs = is_doc_path(path)
        is_example = "example" in path or "demo" in path

        # Source-code-only questions must not return documentation chunks.
        if source_only_query and is_docs:
            del fused[i]
            continue

        if is_test:
            fused[i] *= 0.6

        if overall_workflow_query:
            if is_example:
                fused[i] *= 0.7

        elif architecture_query or workflow_query:
            if is_docs:
                fused[i] *= 0.65

            if is_example:
                fused[i] *= 0.7

        elif (documentation_query or example_query) and is_docs:
            fused[i] *= 1.5

        if workflow_query and not (chunks[i].get("symbol") or "").strip():
            fused[i] *= 0.5

    if requested_functions:
        exact_matches = [
            i for i in fused
            if (chunks[i].get("symbol") or "").lower() in requested_functions
        ]

        if exact_matches:
            related_matches = []

            for i in fused:
                if i in exact_matches:
                    continue

                chunk_text = chunks[i]["text"]

                if any(
                    re.search(rf"\b{re.escape(name)}\b", chunk_text)
                    for name in requested_functions
                ):
                    related_matches.append(i)

            top = (exact_matches + related_matches)[:k]
        else:
            top = sorted(fused, key=lambda i: -fused[i])[:k]
    else:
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



def answer_question(
    repo_id: str,
    question: str,
    analysis_context: dict | None = None,
) -> dict:
    overall_workflow_query = _is_overall_workflow_query(question)

    hits = retrieve(
        repo_id,
        question,
        analysis_context=analysis_context,
    )

    if not hits:
        if _is_documentation_query(question) and not any(
            is_doc_path(c["path"]) for c in _load(repo_id)[0]
        ):
            return {"answer": MISSING_DOCS, "references": [], "mode": "none"}

        return {"answer": NOT_FOUND, "references": [], "mode": "none"}
    refs = _refs(hits)  # references come from retrieved chunks only, never from model output

    if _is_flowchart_request(question) and llm_available():
        try:
            diagram = _generate_flowchart(question, hits)

            if "```mermaid" in diagram and "flowchart" in diagram:
                return {
                    "answer": diagram,
                    "references": refs,
                    "mode": "diagram",
                }

            log.warning("Gemini returned an invalid Mermaid flowchart.")

        except Exception as exc:
            log.warning("Flowchart generation failed: %s", exc)
    if llm_available():
        context = "\n\n".join(
            f"[{i + 1}] {h['text']}" for i, h in enumerate(hits)
        )

        project_context = ""

        if overall_workflow_query and analysis_context:
            project_context = (
                "\n\nRepository Analysis Context:\n"
                f"Overview: {analysis_context.get('overview', '')}\n"
                f"Technologies: {analysis_context.get('technologies', {})}\n"
                f"Entry Points: {analysis_context.get('entry_points', [])}\n"
                f"Recommended Reading Order: "
                f"{analysis_context.get('reading_order', [])}\n"
            )

        if _is_documentation_query(question):
            chunks, _ = _load(repo_id)
            doc_paths = sorted({
                c["path"] for c in chunks if is_doc_path(c["path"])
            })

            user_prompt = (
                f"Documentation files in repository: {', '.join(doc_paths)}\n\n"
                f"{project_context}\n"
                f"Snippets:\n{context}\n\nQuestion: {question}"
            )
        else:
            user_prompt = (
                f"{project_context}\n"
                f"Snippets:\n{context}\n\nQuestion: {question}"
            )

        try:
            text = complete(SYSTEM, user_prompt, max_tokens=1200)
            return {"answer": text, "references": refs, "mode": "llm"}

        except Exception as exc:
            log.warning(
                "LLM call failed, returning extractive answer: %s", exc
            )

    lines = [
        f"- `{r['path']}` lines {r['start_line']}-{r['end_line']}"
        + (f" ({r['symbol']})" if r["symbol"] else "")
        for r in refs
    ]

    return {
        "answer": (
            "No language model is configured, so here are the most "
            "relevant places in the code:\n\n" + "\n".join(lines)
        ),
        "references": refs,
        "mode": "extractive",
    }
def _is_flowchart_request(question: str) -> bool:
    """Identify requests asking for a visual code flow."""
    terms = (
        "flowchart",
        "flow chart",
        "flow diagram",
        "draw a diagram",
        "generate a diagram",
        "visualize the flow",
    )
    return any(term in question.lower() for term in terms)

def _generate_flowchart(question: str, hits: list[dict]) -> str:
    """Generate a Mermaid flowchart grounded only in retrieved code."""
    context = "\n\n".join(
        f"[{i + 1}] File: {h['path']}\n{h['text']}"
        for i, h in enumerate(hits)
    )

    prompt = (
        "Generate a Mermaid flowchart for the user's codebase question.\n\n"
        "STRICT OUTPUT RULES:\n"
        "1. Output ONLY one Mermaid code block. No introduction, explanation, "
        "numbered list, or text outside the code block.\n"
        "2. The code block MUST start with ```mermaid.\n"
        "3. The first diagram line MUST be flowchart TD.\n"
        "4. Use ONLY the supplied source-code snippets.\n"
        "5. Represent the actual execution sequence and decision branches.\n"
        "6. Include function calls and return steps where supported by the code.\n"
        "7. Use descriptive node labels.\n"
        "8. Use classDef and class statements for node colours.\n"
        "9. Keep Mermaid syntax valid and simple.\n"
        "10. Do not use HTML, links, click directives, or external resources.\n"
        "11. Do not invent missing implementation details.\n\n"
        f"Retrieved code:\n{context}\n\n"
        f"User request: {question}\n\n"
        "Return exactly this format:\n"
        "```mermaid\n"
        "flowchart TD\n"
        "A[Start] --> B[Next step]\n"
        "```\n"
    )

    return complete(
        "You are a codebase flowchart generator. "
        "You MUST return valid Mermaid syntax inside exactly one Mermaid code block.",
        prompt,
        max_tokens=1600,
    )


    prompt = (
        "Analyze the following retrieved source-code snippets and answer the user's request "
        "with a flowchart.\n\n"
        "STRICT RULES:\n"
        "1. Use ONLY the supplied code snippets. Never invent steps or behaviour.\n"
        "2. Return a short explanation followed by exactly one Mermaid code block.\n"
        "3. The Mermaid diagram must begin with 'flowchart TD'.\n"
        "4. Use descriptive node labels and decision nodes where supported by the code.\n"
        "5. Use classDef and class statements to apply different colours to nodes.\n"
        "6. Keep Mermaid syntax valid and simple.\n"
        "7. Do not use HTML, links, click directives, or external resources.\n"
        "8. Cite supporting snippets in the explanation using [1], [2], etc.\n\n"
        f"Retrieved code:\n{context}\n\n"
        f"User request: {question}"
    )

    return complete(
        "You are a codebase analyst. Generate accurate, readable Mermaid flowcharts.",
        prompt,
        max_tokens=1200,
    )