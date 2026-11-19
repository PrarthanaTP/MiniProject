"""Recommended reading order: entry points, then what they pull in, then the most-imported files."""
import networkx as nx


def _is_test(path: str) -> bool:
    low = f"/{path.lower()}"
    name = low.rsplit("/", 1)[-1]
    return "/tests/" in low or "/test/" in low or name.startswith("test_") or ".test." in name or ".spec." in name


def compute_reading_order(g: nx.DiGraph, entry_points: list[str], limit: int = 30) -> list[dict]:
    indeg = dict(g.in_degree())
    foundational = lambda n: (-indeg.get(n, 0), n)  # noqa: E731  most-imported first, then by name
    order, why, seen = [], {}, set()

    def add(path, reason):
        if path not in seen:
            seen.add(path)
            order.append(path)
            why[path] = reason

    eps = [e for e in entry_points if e in g]
    for e in eps:
        add(e, "Entry point. Start here to see how the project boots.")

    frontier = list(eps)
    while frontier and len(order) < limit:
        nxt = []
        for f in frontier:
            for d in sorted(g.successors(f), key=foundational):
                if d not in seen and not _is_test(d):
                    used = indeg.get(d, 0)
                    extra = f" and {used - 1} other file{'s' if used > 2 else ''}" if used > 1 else ""
                    add(d, f"Imported by {f.rsplit('/', 1)[-1]}{extra}.")
                    nxt.append(d)
        frontier = nxt

    def _noise(n):  # empty package markers add nothing to a reading list
        return n.endswith("__init__.py") and g.in_degree(n) == 0 and g.out_degree(n) == 0

    for n in sorted((n for n in g if n not in seen and not _is_test(n) and not _noise(n)), key=foundational):
        used = indeg.get(n, 0)
        add(n, f"Imported by {used} file{'s' if used != 1 else ''}." if used else "Not imported by other files.")

    return [{"rank": i + 1, "path": p, "reason": why[p]} for i, p in enumerate(order[:limit])]
