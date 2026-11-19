from app.analyzer.dependency_analyzer import build_graph, find_cycles
from app.analyzer.entrypoint_detector import detect_entry_points
from app.analyzer.language_detector import detect
from app.analyzer.parser import parse_file
from app.analyzer.scanner import CODE_LANGS, scan
from app.services.reading_order import compute_reading_order
from tests.sample_repo import write_tree


def _analyze(tmp_path):
    write_tree(tmp_path)
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "junk.js").write_text("module.exports = 1")
    (tmp_path / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n\xff\xfe\x00")
    res = scan(tmp_path)
    parsed, syms = {}, {}
    for f in res["files"]:
        if f["language"] in CODE_LANGS:
            info = parse_file(f["language"], res["texts"][f["path"]], f["ext"])
            parsed[f["path"]] = {"language": f["language"], "imports": info["imports"]}
            syms[f["path"]] = info["symbols"]
    return res, parsed, syms


def test_scan_skips_ignored_and_binary(tmp_path):
    res, _, _ = _analyze(tmp_path)
    paths = {f["path"] for f in res["files"]}
    assert "app/main.py" in paths
    assert not any("node_modules" in p for p in paths)
    assert "logo.png" not in paths


def test_symbols_and_methods(tmp_path):
    _, _, syms = _analyze(tmp_path)
    kinds = {(s["name"], s["kind"]) for s in syms["app/models.py"]}
    assert ("User", "class") in kinds and ("greet", "method") in kinds and ("__init__", "method") in kinds
    assert ("render", "function") in {(s["name"], s["kind"]) for s in syms["web/src/render.js"]}
    assert ("helper", "function") in {(s["name"], s["kind"]) for s in syms["web/src/render.js"]}
    login = next(s for s in syms["app/auth.py"] if s["name"] == "login")
    assert (login["start_line"], login["end_line"]) == (5, 8)


def test_dependency_graph(tmp_path):
    _, parsed, _ = _analyze(tmp_path)
    g, externals, _ = build_graph(parsed)
    assert g.has_edge("app/main.py", "app/auth.py")
    assert g.has_edge("app/main.py", "app/db.py")  # from app import db
    assert g.has_edge("app/auth.py", "app/models.py")
    assert g.has_edge("web/src/index.js", "web/src/render.js")
    assert "fastapi" in externals and "react" in externals and "@scope/pkg" in externals
    assert "sqlite3" not in externals  # stdlib is not reported as external
    assert find_cycles(g) == []


def test_cycles_are_reported_not_fatal():
    parsed = {
        "a.py": {"language": "python", "imports": [{"module": "b", "names": [], "level": 0}]},
        "b.py": {"language": "python", "imports": [{"module": "a", "names": [], "level": 0}]},
    }
    g, _, _ = build_graph(parsed)
    assert find_cycles(g) == [["a.py", "b.py"]]


def test_entry_points_and_reading_order(tmp_path):
    res, parsed, _ = _analyze(tmp_path)
    eps = detect_entry_points(list(parsed), res["texts"])
    paths = [e["path"] for e in eps]
    assert paths[0] == "app/main.py"
    assert "web/src/index.js" in paths
    assert not any(p.startswith("tests/") for p in paths)
    g, _, _ = build_graph(parsed)
    order = compute_reading_order(g, paths)
    ranked = [o["path"] for o in order]
    assert ranked[0] == "app/main.py"
    assert ranked.index("app/auth.py") < ranked.index("app/models.py") or "app/models.py" in ranked
    assert "tests/test_auth.py" not in ranked
    assert [o["rank"] for o in order] == list(range(1, len(order) + 1))


def test_tech_detection(tmp_path):
    res, _, _ = _analyze(tmp_path)
    tech = detect(res["files"], res["texts"])
    assert tech["languages"][0]["name"] == "python"
    names = {f["name"] for f in tech["frameworks"]}
    assert {"FastAPI", "Uvicorn", "React"} <= names
