import re
import shutil
import zipfile
from pathlib import Path

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    UploadFile,
)
from fastapi import File as UploadField
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ...config import settings
from ...database.connection import get_db
from ...database.models import (
    Analysis,
    ChatMessage,
    Dependency,
    File,
    Repository,
    Symbol,
)
from ...rag.retriever import answer_question
from ...services.pipeline import run_pipeline
from ...services.repository_loader import download_github, safe_extract_zip

router = APIRouter(prefix="/repositories", tags=["repositories"])

GITHUB_RE = re.compile(r"^https://github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?/?$")
CODE_LANGS = ("python", "javascript", "typescript")
MB = 1024 * 1024


# ------------------------------------------------------------------ schemas
class GithubIn(BaseModel):
    url: str = Field(max_length=300)


class ChatIn(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


# ------------------------------------------------------------------ helpers
def _repo(db: Session, repo_id: str) -> Repository:
    repo = db.get(Repository, repo_id)
    if not repo:
        raise HTTPException(404, "Repository not found")
    return repo


def _ready(db: Session, repo_id: str) -> Repository:
    repo = _repo(db, repo_id)
    if repo.status != "done":
        raise HTTPException(409, f"Analysis is not finished (status: {repo.status}, stage: {repo.stage})")
    return repo


def _analysis(db: Session, repo_id: str) -> Analysis:
    a = db.get(Analysis, repo_id)
    if not a:
        raise HTTPException(409, "Analysis is not available")
    return a


# ------------------------------------------------------------------ create
@router.post("/github", status_code=202)
def add_github(body: GithubIn, bg: BackgroundTasks, db: Session = Depends(get_db)):
    m = GITHUB_RE.match(body.url.strip())
    if not m:
        raise HTTPException(422, "Enter a public GitHub repository URL, like https://github.com/owner/name")
    owner, name = m.groups()
    repo = Repository(name=f"{owner}/{name}", source="github", github_url=body.url.strip())
    db.add(repo)
    db.commit()
    dest = settings.repos_dir / repo.id
    bg.add_task(
        run_pipeline, repo.id,
        lambda: download_github(owner, name, dest, max_zip_bytes=settings.max_zip_mb * MB,
                                max_entries=settings.max_files * 4,
                                max_total_bytes=settings.max_extracted_mb * MB, token=settings.github_token),
    )
    return {"id": repo.id, "status": repo.status}



@router.post("/upload", status_code=202)
async def upload_zip(bg: BackgroundTasks, file: UploadFile = UploadField(...), db: Session = Depends(get_db)):
    filename = file.filename or "upload.zip"
    if not filename.lower().endswith(".zip"):
        raise HTTPException(422, "Upload a .zip file")

    repo = Repository(name=Path(filename).stem[:150], source="zip")
    db.add(repo)
    db.commit()

    settings.repos_dir.mkdir(parents=True, exist_ok=True)
    tmp = settings.repos_dir / f"{repo.id}.zip"

    try:
        size = 0
        with tmp.open("wb") as out:
            while chunk := await file.read(MB):
                size += len(chunk)
                if size > settings.max_zip_mb * MB:
                    raise HTTPException(
                        413, f"ZIP is larger than {settings.max_zip_mb} MB"
                    )
                out.write(chunk)

        if not zipfile.is_zipfile(tmp):
            raise HTTPException(422, "That file is not a valid ZIP archive")

    except Exception:
        tmp.unlink(missing_ok=True)
        db.delete(repo)
        db.commit()
        raise

    dest = settings.repos_dir / repo.id

    def load():
        try:
            return safe_extract_zip(
                tmp,
                dest,
                max_entries=settings.max_files * 4,
                max_total_bytes=settings.max_extracted_mb * MB,
            )
        finally:
            tmp.unlink(missing_ok=True)

    bg.add_task(run_pipeline, repo.id, load)
    return {"id": repo.id, "status": repo.status}



# ------------------------------------------------------------------ status + analysis
@router.get("/{repo_id}/status")
def status(repo_id: str, db: Session = Depends(get_db)):
    r = _repo(db, repo_id)
    return {"id": r.id, "name": r.name, "source": r.source, "status": r.status, "stage": r.stage, "error": r.error}


@router.get("/{repo_id}/overview")
def overview(repo_id: str, db: Session = Depends(get_db)):
    r = _ready(db, repo_id)
    a = _analysis(db, repo_id)
    return {"name": r.name, "overview": a.overview, "entry_points": a.entry_points,
            "stats": (a.technologies or {}).get("stats", {}), "languages": (a.technologies or {}).get("languages", [])}


@router.get("/{repo_id}/technologies")
def technologies(repo_id: str, db: Session = Depends(get_db)):
    _ready(db, repo_id)
    return _analysis(db, repo_id).technologies


@router.get("/{repo_id}/files")
def files(repo_id: str, db: Session = Depends(get_db)):
    _ready(db, repo_id)
    rows = db.query(File).filter_by(repo_id=repo_id).order_by(File.path).all()
    return [{"path": f.path, "name": f.name, "language": f.language, "size": f.size, "lines": f.lines} for f in rows]


@router.get("/{repo_id}/symbols")
def symbols(repo_id: str, path: str | None = None, kind: str | None = None, db: Session = Depends(get_db)):
    _ready(db, repo_id)
    q = db.query(Symbol, File.path).join(File, Symbol.file_id == File.id).filter(Symbol.repo_id == repo_id)
    if path:
        q = q.filter(File.path == path)
    if kind:
        q = q.filter(Symbol.kind == kind)
    return [{"name": s.name, "kind": s.kind, "path": p, "start_line": s.start_line, "end_line": s.end_line}
            for s, p in q.order_by(File.path, Symbol.start_line).limit(2000).all()]


@router.get("/{repo_id}/dependencies")
def dependencies(repo_id: str, db: Session = Depends(get_db)):
    _ready(db, repo_id)
    deps = db.query(Dependency).filter_by(repo_id=repo_id).all()
    tech = _analysis(db, repo_id).technologies or {}
    return {
        "local": [{"source": d.source, "target": d.target} for d in deps if d.kind == "local"],
        "external": tech.get("external_packages", []),
        "cycles": tech.get("cycles", []),
        "note": "Static analysis of import statements only. Dynamic imports and runtime wiring are not captured.",
    }


@router.get("/{repo_id}/graph")
def graph(repo_id: str, db: Session = Depends(get_db)):
    _ready(db, repo_id)
    code = db.query(File).filter(File.repo_id == repo_id, File.language.in_(CODE_LANGS)).all()
    edges = [(d.source, d.target) for d in
             db.query(Dependency).filter_by(repo_id=repo_id, kind="local").all()]
    indeg, outdeg = {}, {}
    for a, b in edges:
        outdeg[a] = outdeg.get(a, 0) + 1
        indeg[b] = indeg.get(b, 0) + 1
    tech = _analysis(db, repo_id).technologies or {}
    return {
        "nodes": [{"id": f.path, "label": f.name, "language": f.language, "lines": f.lines,
                   "in": indeg.get(f.path, 0), "out": outdeg.get(f.path, 0)} for f in code],
        "edges": [{"source": a, "target": b} for a, b in edges],
        "external": tech.get("external_packages", []),
        "cycles": tech.get("cycles", []),
    }


@router.get("/{repo_id}/reading-order")
def reading_order(repo_id: str, db: Session = Depends(get_db)):
    _ready(db, repo_id)
    a = _analysis(db, repo_id)
    return {"entry_points": a.entry_points, "order": a.reading_order,
            "note": "Heuristic: entry points first, then what they import, then the most-imported files."}


# ------------------------------------------------------------------ source access
@router.get("/{repo_id}/file")
def get_file(repo_id: str, path: str = Query(..., max_length=1000), db: Session = Depends(get_db)):
    repo = _ready(db, repo_id)
    rec = db.query(File).filter_by(repo_id=repo_id, path=path).first()  # allow-list: only scanned files
    root = Path(repo.path).resolve()
    target = (root / path).resolve()
    if not rec or not target.is_relative_to(root) or not target.is_file():
        raise HTTPException(404, "File not found")
    syms = db.query(Symbol).filter_by(file_id=rec.id).order_by(Symbol.start_line).all()
    imports = [d.target for d in db.query(Dependency).filter_by(repo_id=repo_id, source=path, kind="local")]
    external = [d.target for d in db.query(Dependency).filter_by(repo_id=repo_id, source=path, kind="external")]
    imported_by = [d.source for d in db.query(Dependency).filter_by(repo_id=repo_id, target=path, kind="local")]
    return {
        "path": path, "language": rec.language, "lines": rec.lines, "size": rec.size,
        "content": target.read_text(encoding="utf-8", errors="replace"),
        "symbols": [{"name": s.name, "kind": s.kind, "start_line": s.start_line, "end_line": s.end_line} for s in syms],
        "imports": sorted(imports), "external": sorted(external), "imported_by": sorted(imported_by),
    }


# ------------------------------------------------------------------ chat
@router.get("/{repo_id}/chat")
def chat_history(repo_id: str, db: Session = Depends(get_db)):
    _repo(db, repo_id)
    rows = db.query(ChatMessage).filter_by(repo_id=repo_id).order_by(ChatMessage.id).limit(100).all()
    return [{"question": m.question, "answer": m.answer, "references": m.references} for m in rows]


@router.post("/{repo_id}/chat")
def chat(repo_id: str, body: ChatIn, db: Session = Depends(get_db)):
    _ready(db, repo_id)

    analysis = _analysis(db, repo_id)

    analysis_context = {
        "overview": analysis.overview,
        "technologies": analysis.technologies or {},
        "entry_points": analysis.entry_points or [],
        "reading_order": (analysis.reading_order or [])[:10],
    }

    result = answer_question(
        repo_id,
        body.question.strip(),
        analysis_context=analysis_context,
    )

    db.add(ChatMessage(
        repo_id=repo_id,
        question=body.question.strip(),
        answer=result["answer"],
        references=result["references"],
    ))
    db.commit()

    return result


@router.delete("/{repo_id}", status_code=204)
def delete_repository(repo_id: str, db: Session = Depends(get_db)):
    repo = _repo(db, repo_id)
    for model in (ChatMessage, Dependency, Symbol, File):
        db.query(model).filter_by(repo_id=repo_id).delete()
    db.query(Analysis).filter_by(repo_id=repo_id).delete()
    if repo.path:
        shutil.rmtree(repo.path, ignore_errors=True)
    db.delete(repo)
    db.commit()
