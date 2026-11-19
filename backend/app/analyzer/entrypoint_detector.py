"""Heuristic entry-point detection. Results are guesses and are labelled as such in the UI."""
import json
import posixpath
import re

NAME_SCORES = {
    "main.py": 5, "manage.py": 5, "__main__.py": 5, "app.py": 4, "server.py": 4, "wsgi.py": 3,
    "asgi.py": 3, "run.py": 3, "server.js": 5, "server.ts": 5, "index.js": 4, "index.ts": 4,
    "main.js": 4, "main.ts": 4, "main.tsx": 4, "main.jsx": 4, "app.js": 3, "app.ts": 3,
    "index.tsx": 3, "index.jsx": 3,
}
SIGNALS = [
    (re.compile(r"""if\s+__name__\s*==\s*['"]__main__['"]"""), 4, "has a __main__ guard"),
    (re.compile(r"uvicorn\.run\("), 4, "starts a Uvicorn server"),
    (re.compile(r"\bFastAPI\("), 4, "creates a FastAPI app"),
    (re.compile(r"\bFlask\("), 4, "creates a Flask app"),
    (re.compile(r"\bexpress\(\)"), 3, "creates an Express app"),
    (re.compile(r"\.listen\("), 3, "starts an HTTP listener"),
    (re.compile(r"createRoot\(|ReactDOM\.render\("), 4, "mounts the React app"),
    (re.compile(r"argparse\.ArgumentParser|click\.command|typer\.Typer"), 2, "defines a command-line interface"),
]


def _sentence(text: str) -> str:
    return text[:1].upper() + text[1:]  # unlike str.capitalize(), keeps "FastAPI" intact


def _is_test(path: str) -> bool:
    low = path.lower()
    name = low.rsplit("/", 1)[-1]
    return "/tests/" in f"/{low}" or "/test/" in f"/{low}" or name.startswith("test_") or ".test." in name or ".spec." in name


def detect_entry_points(code_paths: list[str], texts: dict[str, str], limit: int = 6) -> list[dict]:
    declared: dict[str, str] = {}
    for p, text in texts.items():
        if p.rsplit("/", 1)[-1] != "package.json":
            continue
        try:
            data = json.loads(text)
        except Exception:
            continue
        if isinstance(data.get("main"), str):
            declared[posixpath.normpath(posixpath.join(posixpath.dirname(p), data["main"]))] = "declared as main in package.json"

    found = []
    for path in code_paths:
        if _is_test(path):
            continue
        score, reasons = 0.0, []
        name = path.rsplit("/", 1)[-1]
        if name in NAME_SCORES:
            score += NAME_SCORES[name]
            reasons.append(f"conventional entry file name ({name})")
        text = texts.get(path, "")
        for rx, pts, why in SIGNALS:
            if rx.search(text):
                score += pts
                reasons.append(why)
        if path in declared:
            score += 4
            reasons.append(declared[path])
        score -= 0.5 * path.count("/")  # shallower files are more likely entry points
        if score >= 4:
            found.append({"path": path, "score": round(score, 1), "reason": _sentence("; ".join(reasons))})
    found.sort(key=lambda e: (-e["score"], e["path"]))
    return found[:limit]
