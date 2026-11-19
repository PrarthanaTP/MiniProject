"""Detect languages, frameworks, libraries and tooling from file lists and manifests."""
import json
import re
import tomllib
from collections import defaultdict

from .scanner import DATA_LANGS

PY_FRAMEWORKS = {
    "fastapi": "FastAPI", "flask": "Flask", "django": "Django", "sqlalchemy": "SQLAlchemy",
    "pydantic": "Pydantic", "celery": "Celery", "pytest": "pytest", "pandas": "pandas",
    "numpy": "NumPy", "torch": "PyTorch", "tensorflow": "TensorFlow", "streamlit": "Streamlit",
    "uvicorn": "Uvicorn", "chromadb": "ChromaDB", "langchain": "LangChain", "scikit-learn": "scikit-learn",
}
JS_FRAMEWORKS = {
    "react": "React", "next": "Next.js", "vue": "Vue", "svelte": "Svelte", "express": "Express",
    "vite": "Vite", "tailwindcss": "Tailwind CSS", "jest": "Jest", "vitest": "Vitest",
    "typescript": "TypeScript", "@angular/core": "Angular", "@nestjs/core": "NestJS",
    "react-router-dom": "React Router", "axios": "Axios", "redux": "Redux", "webpack": "webpack",
}
TOOLING_BY_FILE = {
    "Dockerfile": "Docker", "docker-compose.yml": "Docker Compose", "Makefile": "Make",
    ".eslintrc.json": "ESLint", "tsconfig.json": "TypeScript config", "pytest.ini": "pytest",
}


def _req_names(text: str) -> list[str]:
    names = []
    for line in text.splitlines():
        line = line.split("#")[0].strip()
        if line and not line.startswith("-"):
            names.append(re.split(r"[<>=!~\[; ]", line)[0].lower())
    return names


def _pyproject_names(text: str) -> list[str]:
    try:
        data = tomllib.loads(text)
    except Exception:
        return []
    deps = list(data.get("project", {}).get("dependencies", []))
    deps += list(data.get("tool", {}).get("poetry", {}).get("dependencies", {}).keys())
    return [re.split(r"[<>=!~\[; ]", d)[0].lower() for d in deps if d.lower() != "python"]


def _package_json_names(text: str) -> list[str]:
    try:
        data = json.loads(text)
    except Exception:
        return []
    return list(data.get("dependencies", {})) + list(data.get("devDependencies", {}))


def detect(files: list[dict], texts: dict[str, str]) -> dict:
    lang_files, lang_lines = defaultdict(int), defaultdict(int)
    for f in files:
        lang = f["language"]
        if lang and lang not in DATA_LANGS:
            lang_files[lang] += 1
            lang_lines[lang] += f["lines"]
    total = sum(lang_lines.values()) or 1
    languages = [
        {"name": n, "files": lang_files[n], "lines": lang_lines[n], "percent": round(100 * lang_lines[n] / total, 1)}
        for n in sorted(lang_lines, key=lambda x: -lang_lines[x])
    ]

    libraries: list[str] = []
    frameworks: dict[str, str] = {}
    for path, text in texts.items():
        base = path.rsplit("/", 1)[-1]
        if base == "requirements.txt":
            names, table = _req_names(text), PY_FRAMEWORKS
        elif base == "pyproject.toml":
            names, table = _pyproject_names(text), PY_FRAMEWORKS
        elif base == "package.json":
            names, table = _package_json_names(text), JS_FRAMEWORKS
        else:
            continue
        for n in names:
            if n not in libraries:
                libraries.append(n)
            if n in table:
                frameworks[table[n]] = path

    paths = {f["path"] for f in files}
    tooling = sorted({
        label for p in paths for fname, label in TOOLING_BY_FILE.items() if p.rsplit("/", 1)[-1] == fname
    })
    if any(p.startswith(".github/workflows/") for p in paths):
        tooling.append("GitHub Actions")

    return {
        "languages": languages,
        "frameworks": [{"name": k, "source": v} for k, v in sorted(frameworks.items())],
        "libraries": libraries[:80],
        "tooling": tooling,
    }
