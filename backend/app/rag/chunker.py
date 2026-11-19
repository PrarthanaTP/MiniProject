"""Split files into retrievable chunks that always carry path + line numbers."""
import json
from pathlib import Path


def chunk_file(path: str, language: str | None, text: str, symbols: list[dict], max_lines: int = 80) -> list[dict]:
    lines = text.splitlines()
    if not lines:
        return []
    chunks = []

    def add(start, end, label, symbol=""):
        body = "\n".join(lines[start - 1:end])
        chunks.append({
            "text": f"# {path}:{start}-{end} ({label})\n{body}",
            "path": path, "symbol": symbol, "start_line": start, "end_line": end, "language": language or "",
        })

    if symbols:
        add(1, min(len(lines), 25), "file header")
        for s in symbols:
            cap = 30 if s["kind"] == "class" else max_lines  # class bodies are covered by their methods
            end = min(s["end_line"], s["start_line"] + cap - 1, len(lines))
            add(s["start_line"], end, f"{s['kind']} {s['name']}", s["name"])
    else:  # markdown, config, or files with no detected symbols: sliding window
        step = max_lines - 10
        for start in range(1, len(lines) + 1, step):
            add(start, min(start + max_lines - 1, len(lines)), "excerpt")
    return chunks


def save_chunks(index_dir, repo_id: str, chunks: list[dict]) -> None:
    index_dir = Path(index_dir)
    index_dir.mkdir(parents=True, exist_ok=True)
    (index_dir / f"{repo_id}.chunks.json").write_text(json.dumps(chunks), encoding="utf-8")


def load_chunks(index_dir, repo_id: str) -> list[dict]:
    p = Path(index_dir) / f"{repo_id}.chunks.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
