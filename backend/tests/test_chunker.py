
from app.rag.chunker import chunk_file


def test_all_lines_are_included_when_symbols_exist():
    text = "\n".join(f"line {i}" for i in range(1, 151))

    symbols = [
        {
            "kind": "function",
            "name": "process_data",
            "start_line": 40,
            "end_line": 130,
        }
    ]

    chunks = chunk_file(
        "src/example.py",
        "python",
        text,
        symbols,
        max_lines=20,
    )

    covered_lines = set()

    for chunk in chunks:
        covered_lines.update(
            range(chunk["start_line"], chunk["end_line"] + 1)
        )

    assert covered_lines == set(range(1, 151))


def test_long_symbols_are_split_into_chunks():
    text = "\n".join(f"line {i}" for i in range(1, 101))

    symbols = [
        {
            "kind": "function",
            "name": "long_function",
            "start_line": 10,
            "end_line": 90,
        }
    ]

    chunks = chunk_file(
        "src/example.py",
        "python",
        text,
        symbols,
        max_lines=20,
    )

    symbol_chunks = [
        chunk for chunk in chunks
        if chunk["symbol"] == "long_function"
    ]

    assert len(symbol_chunks) > 1

    for chunk in symbol_chunks:
        assert chunk["end_line"] - chunk["start_line"] + 1 <= 20


def test_header_chunk_remains_first():
    text = "import os\n\ndef example():\n    return 1"

    symbols = [
        {
            "kind": "function",
            "name": "example",
            "start_line": 3,
            "end_line": 4,
        }
    ]

    chunks = chunk_file("example.py", "python", text, symbols)

    assert chunks[0]["text"].startswith("# example.py:1-")


def test_all_lines_are_included_without_symbols():
    text = "\n".join(f"line {i}" for i in range(1, 101))

    chunks = chunk_file(
        "README.md",
        "markdown",
        text,
        [],
        max_lines=20,
    )

    covered_lines = set()

    for chunk in chunks:
        covered_lines.update(
            range(chunk["start_line"], chunk["end_line"] + 1)
        )

    assert covered_lines == set(range(1, 101))
