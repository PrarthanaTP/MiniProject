"""Resolve imports to repository files and build a directed dependency graph."""
import posixpath
import sys
from collections import Counter
from pathlib import PurePosixPath

import networkx as nx

JS_EXTS = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs")
STDLIB = set(getattr(sys, "stdlib_module_names", ()))


# ---------------------------------------------------------------------------- Python
def _python_index(paths):
    full, suffix = {}, {}
    for p in paths:
        if not p.endswith(".py"):
            continue
        parts = p[:-3].split("/")
        if parts[-1] == "__init__":
            parts = parts[:-1]
        if not parts:
            continue
        full[".".join(parts)] = p
        for i in range(1, len(parts)):  # supports src/ layouts: "src.pkg.mod" is also "pkg.mod"
            suffix.setdefault(".".join(parts[i:]), set()).add(p)
    return full, {k: next(iter(v)) for k, v in suffix.items() if len(v) == 1}


def _resolve_python(path, imp, full, suffix):
    """Return (targets, external_root). One of them is empty."""
    mod, level, names = imp["module"], imp["level"], imp.get("names", [])
    if level:
        base = PurePosixPath(path).parent.parts
        if level - 1 > len(base):
            return [], None
        base = base[: len(base) - (level - 1)]
        prefix = ".".join(x for x in (".".join(base), mod) if x)
        lookup = lambda m: full.get(m)  # noqa: E731  relative imports are exact
    else:
        prefix = mod
        lookup = lambda m: full.get(m) or suffix.get(m)  # noqa: E731

    targets = []
    for n in names:
        t = lookup(f"{prefix}.{n}" if prefix else n)
        if t:
            targets.append(t)
    if not targets and prefix:
        t = lookup(prefix)
        if t:
            targets.append(t)
    if targets:
        return targets, None
    if level == 0 and mod:
        root = mod.split(".")[0]
        return [], (None if root in STDLIB else root)
    return [], None


# ---------------------------------------------------------------------------- JS / TS
def _package_name(spec: str) -> str | None:
    if spec.startswith(("node:", "data:", "http")):
        return None
    parts = spec.split("/")
    return "/".join(parts[:2]) if spec.startswith("@") else parts[0]


def _resolve_js(path, spec, all_paths):
    """Return (target, external_name)."""
    if spec.startswith("."):
        bases = [posixpath.normpath(posixpath.join(posixpath.dirname(path), spec))]
    elif spec.startswith(("@/", "~/")):  # common bundler alias for src/
        rest, bases = spec[2:], []
        parts = path.split("/")[:-1]
        for i in range(len(parts), -1, -1):
            bases.append("/".join(parts[:i] + ["src", rest]))
    else:
        return None, _package_name(spec)
    for base in bases:
        for cand in [base] + [base + e for e in JS_EXTS] + [f"{base}/index{e}" for e in JS_EXTS]:
            if cand in all_paths:
                return cand, None
    return None, None  # local asset (css, svg...) or unresolved


# ---------------------------------------------------------------------------- graph
def build_graph(parsed: dict[str, dict]):
    """parsed = {path: {"language": str, "imports": [...]}}

    Returns (graph, externals, edges_ext) where
      graph: DiGraph, edge A->B means "A imports B" (attr kind="local")
      externals: Counter {package: number of files importing it}
      edges_ext: set of (source_path, package)
    """
    paths = set(parsed)
    full, suffix = _python_index(paths)
    g = nx.DiGraph()
    for p, info in parsed.items():
        g.add_node(p, language=info["language"])
    edges_ext: set[tuple[str, str]] = set()
    for path, info in parsed.items():
        for imp in info["imports"]:
            if info["language"] == "python":
                targets, ext = _resolve_python(path, imp, full, suffix)
            else:
                t, ext = _resolve_js(path, imp["module"], paths)
                targets = [t] if t else []
            for t in targets:
                if t != path:
                    g.add_edge(path, t, kind="local")
            if ext:
                edges_ext.add((path, ext))
    externals = Counter(pkg for _, pkg in edges_ext)
    return g, externals, edges_ext


def find_cycles(g: nx.DiGraph, limit: int = 10) -> list[list[str]]:
    """Groups of files that import each other (circular dependencies)."""
    groups = [sorted(c) for c in nx.strongly_connected_components(g) if len(c) > 1]
    return sorted(groups, key=len, reverse=True)[:limit]
