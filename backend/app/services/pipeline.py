"""The background job: load -> scan -> parse -> graph -> index -> summarize -> persist."""
import logging
import shutil
from collections.abc import Callable
from pathlib import Path

from ..analyzer.dependency_analyzer import build_graph, find_cycles
from ..analyzer.entrypoint_detector import detect_entry_points
from ..analyzer.language_detector import detect
from ..analyzer.parser import parse_file
from ..analyzer.scanner import CODE_LANGS, is_doc_path, scan
from ..config import settings
from ..database.connection import SessionLocal
from ..database.models import Analysis, Dependency, File, Repository, Symbol
from ..rag.chunker import chunk_file, save_chunks
from ..rag.embedder import index_chunks
from ..rag.retriever import forget
from .overview_generator import build_facts, generate_overview
from .reading_order import compute_reading_order
from .repository_loader import UnsafeArchive

log = logging.getLogger(__name__)


def run_pipeline(repo_id: str, load: Callable[[], Path]) -> None:
    db = SessionLocal()
    repo = db.get(Repository, repo_id)

    def stage(name: str) -> None:
        repo.status, repo.stage = "running", name
        db.commit()

    try:
        stage("loading")
        root = Path(load())
        repo.path = str(root)
        db.commit()

        stage("scanning")
        result = scan(root, settings.max_files, settings.max_file_kb)
        files, texts, stats = result["files"], result["texts"], result["stats"]
        if not files:
            raise UnsafeArchive("No readable text files were found in this repository.")
        tech = detect(files, texts)

        stage("parsing")
        parsed, symbols_by_path = {}, {}
        for f in files:
            if f["language"] in CODE_LANGS:
                info = parse_file(f["language"], texts[f["path"]], f["ext"])
                parsed[f["path"]] = {"language": f["language"], "imports": info["imports"]}
                symbols_by_path[f["path"]] = info["symbols"]

        stage("graphing")
        graph, externals_counter, ext_edges = build_graph(parsed)
        externals = [{"name": n, "used_by": c} for n, c in externals_counter.most_common()]
        entries = detect_entry_points(list(parsed), texts)
        reading = compute_reading_order(graph, [e["path"] for e in entries])
        cycles = find_cycles(graph)

        stage("embedding")
        chunks = []
        for f in files:
            if f["path"] in texts and (
                f["language"] in CODE_LANGS or f["language"] == "markdown" or is_doc_path(f["path"])
            ):
                chunks += chunk_file(f["path"], f["language"], texts[f["path"]], symbols_by_path.get(f["path"], []))
        save_chunks(settings.index_dir, repo_id, chunks)
        forget(repo_id)
        tech["vector_index"] = index_chunks(repo_id, chunks)

        stage("summarizing")
        tech.update({"stats": stats, "external_packages": externals, "cycles": cycles})
        overview = generate_overview(build_facts(repo.name, stats, tech, entries, reading, externals, files, texts))

        # persist
        file_rows = {f["path"]: File(repo_id=repo_id, path=f["path"], name=f["name"], ext=f["ext"],
                                     language=f["language"], size=f["size"], lines=f["lines"]) for f in files}
        db.add_all(file_rows.values())
        db.flush()
        db.add_all(
            Symbol(repo_id=repo_id, file_id=file_rows[p].id, name=s["name"], kind=s["kind"],
                   start_line=s["start_line"], end_line=s["end_line"])
            for p, syms in symbols_by_path.items() for s in syms
        )
        db.add_all(Dependency(repo_id=repo_id, source=a, target=b, kind="local") for a, b in graph.edges)
        db.add_all(Dependency(repo_id=repo_id, source=a, target=pkg, kind="external") for a, pkg in sorted(ext_edges))
        db.add(Analysis(repo_id=repo_id, overview=overview, technologies=tech,
                        entry_points=entries, reading_order=reading))
        repo.status, repo.stage = "done", "done"
        db.commit()
    except UnsafeArchive as exc:  # expected user-facing failures
        db.rollback()
        _fail(db, repo, str(exc))
    except Exception:
        log.exception("Analysis failed for %s", repo_id)
        db.rollback()
        _fail(db, repo, "Something went wrong while analyzing this repository.")
    finally:
        db.close()


def _fail(db, repo, message: str) -> None:
    repo.status, repo.error = "failed", message[:500]
    db.commit()
    if repo.path:
        shutil.rmtree(repo.path, ignore_errors=True)
