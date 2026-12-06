"""Walk an extracted repository and describe its files. Never executes anything."""
import os
from pathlib import Path

IGNORE_DIRS = {
    ".git", "node_modules", "dist", "build", "__pycache__", ".venv", "venv", "env",
    ".next", ".nuxt", "target", ".idea", ".vscode", ".pytest_cache", ".mypy_cache",
    "coverage", ".tox", "vendor", "site-packages",
}
IGNORE_FILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "Pipfile.lock", "uv.lock"}

LANG_BY_EXT = {
    ".py": "python", ".js": "javascript", ".jsx": "javascript", ".mjs": "javascript", ".cjs": "javascript",
    ".ts": "typescript", ".tsx": "typescript", ".java": "java", ".go": "go", ".rs": "rust",
    ".rb": "ruby", ".php": "php", ".c": "c", ".h": "c", ".cpp": "cpp", ".cs": "csharp",
    ".html": "html", ".css": "css", ".scss": "css", ".sql": "sql", ".sh": "shell",
    ".md": "markdown", ".json": "json", ".yml": "yaml", ".yaml": "yaml", ".toml": "toml",
}
CODE_LANGS = {"python", "javascript", "typescript"}  # languages we parse deeply
DATA_LANGS = {"markdown", "json", "yaml", "toml"}  # counted as docs/config, not "languages"
MANIFESTS = {"package.json", "requirements.txt", "pyproject.toml"}
README_FILENAMES = {"readme", "readme.md", "readme.markdown", "readme.txt", "readme.rst"}
DOC_EXTENSIONS = {"", ".md", ".markdown", ".txt", ".rst"}


def is_doc_path(path: str) -> bool:
    """Return True for README variants, Markdown files, and text/rst docs under docs/."""
    norm = path.replace("\\", "/").lower()
    name = norm.rsplit("/", 1)[-1]
    if name in README_FILENAMES or name.endswith((".md", ".markdown")):
        return True
    if norm.startswith("docs/") or "/docs/" in norm:
        ext = f".{name.rsplit('.', 1)[-1]}" if "." in name else ""
        return ext in DOC_EXTENSIONS
    return False


def scan(root, max_files: int = 5000, max_file_kb: int = 512) -> dict:
    """Return {"files": [...], "texts": {path: text}, "stats": {...}}.

    `texts` is only kept for code, markdown and manifest files (what later stages need).
    Symlinks, binaries, oversized files and generated folders are skipped.
    """
    root = Path(root)
    files, texts = [], {}
    folders = skipped = 0
    for dirpath, dirnames, names in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORE_DIRS)
        folders += len(dirnames)
        for name in sorted(names):
            p = Path(dirpath) / name
            if p.is_symlink() or name in IGNORE_FILES or name.endswith(".min.js"):
                skipped += 1
                continue
            try:
                size = p.stat().st_size
            except OSError:
                continue
            if size > max_file_kb * 1024 or len(files) >= max_files:
                skipped += 1
                continue
            try:
                text = p.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                skipped += 1  # binary or unreadable
                continue
            rel = p.relative_to(root).as_posix()
            ext = p.suffix.lower()
            lang = LANG_BY_EXT.get(ext)
            lines = text.count("\n") + (1 if text and not text.endswith("\n") else 0)
            files.append({"path": rel, "name": name, "ext": ext, "language": lang, "size": size, "lines": lines})
            if lang in CODE_LANGS or lang == "markdown" or name in MANIFESTS or is_doc_path(rel):
                texts[rel] = text
    return {
        "files": files,
        "texts": texts,
        "stats": {
            "files": len(files),
            "folders": folders,
            "lines": sum(f["lines"] for f in files),
            "skipped": skipped,
        },
    }
