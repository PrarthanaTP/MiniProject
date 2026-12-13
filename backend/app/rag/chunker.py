"""Split files into retrievable chunks that always carry path + line numbers."""
import json
from pathlib import Path



def chunk_file(
    path: str,
    language: str | None,
    text: str,
    symbols: list[dict],
    max_lines: int = 80,
) -> list[dict]:
    lines = text.splitlines()

    if not lines:
        return []

    if max_lines < 1:
        raise ValueError("max_lines must be at least 1")

    chunks = []
    covered = set()

    def add(start, end, label, symbol=""):
        start = max(1, start)
        end = min(len(lines), end)

        if start > end:
            return

        body = "\n".join(lines[start - 1:end])

        chunks.append({
            "text": f"# {path}:{start}-{end} ({label})\n{body}",
            "path": path,
            "symbol": symbol,
            "start_line": start,
            "end_line": end,
            "language": language or "",
        })

        covered.update(range(start, end + 1))

    def add_windowed_range(start, end, label, symbol=""):
        start = max(1, start)
        end = min(len(lines), end)

        if start > end:
            return

        overlap = min(10, max_lines - 1)
        step = max(1, max_lines - overlap)

        for window_start in range(start, end + 1, step):
            window_end = min(window_start + max_lines - 1, end)
            add(window_start, window_end, label, symbol)

    if symbols:
        add(1, min(len(lines), 25), "file header")

        for symbol_info in symbols:
            symbol_start = symbol_info.get("start_line", 1)
            symbol_end = symbol_info.get("end_line", symbol_start)
            symbol_name = symbol_info.get("name", "")
            symbol_kind = symbol_info.get("kind", "symbol")

            add_windowed_range(
                symbol_start,
                symbol_end,
                f"{symbol_kind} {symbol_name}",
                symbol_name,
            )

        line_number = 1

        while line_number <= len(lines):
            if line_number in covered:
                line_number += 1
                continue

            gap_start = line_number

            while (
                line_number <= len(lines)
                and line_number not in covered
            ):
                line_number += 1

            gap_end = line_number - 1

            add_windowed_range(
                gap_start,
                gap_end,
                "module excerpt",
            )

    else:
        step = max(1, max_lines - 10)

        for start in range(1, len(lines) + 1, step):
            add(
                start,
                min(start + max_lines - 1, len(lines)),
                "excerpt",
            )

    return chunks


def save_chunks(index_dir, repo_id: str, chunks: list[dict]) -> None:
    index_dir = Path(index_dir)
    index_dir.mkdir(parents=True, exist_ok=True)
    (index_dir / f"{repo_id}.chunks.json").write_text(json.dumps(chunks), encoding="utf-8")


def load_chunks(index_dir, repo_id: str) -> list[dict]:
    p = Path(index_dir) / f"{repo_id}.chunks.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
