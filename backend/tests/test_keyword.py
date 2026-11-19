from app.rag.chunker import chunk_file
from app.rag.keyword import BM25, tokenize


def test_tokenizer_splits_identifiers():
    toks = tokenize("get_connection and loginRoute")
    assert {"get", "connection", "login", "route", "get_connection"} <= set(toks)


def test_bm25_finds_relevant_chunk():
    docs = [
        "# app/db.py:1-4 (function get_connection)\ndef get_connection(): return sqlite3.connect('x.db')",
        "# app/models.py:1-3 (class User)\nclass User: pass",
        "# app/auth.py:5-8 (function login)\ndef login(name): check the user's password",
    ]
    bm = BM25(docs)
    assert bm.search("how does login check passwords?")[0][0] == 2
    assert bm.search("where is the database connection opened")[0][0] == 0
    assert bm.search("zzzz nothing matches") == []


def test_chunks_carry_line_numbers():
    text = "import os\n\n\ndef a():\n    return 1\n"
    chunks = chunk_file("x.py", "python", text, [{"name": "a", "kind": "function", "start_line": 4, "end_line": 5}])
    assert any(c["symbol"] == "a" and c["start_line"] == 4 and c["end_line"] == 5 for c in chunks)
    assert chunks[0]["text"].startswith("# x.py:1-")
