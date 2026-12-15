
import { lazy, Suspense, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import QueryState from "../components/QueryState.jsx";
import { getGraph } from "../services/api.js";

const DependencyGraph = lazy(() => import("../components/DependencyGraph.jsx"));

const MAX_NODES = 300;

export default function Architecture() {
  const { id } = useParams();
  const q = useQuery({
    queryKey: ["graph", id],
    queryFn: () => getGraph(id),
  });
  const [selected, setSelected] = useState(null);

  return (
    <QueryState q={q}>
      {(g) => (
        <GraphView
          id={id}
          g={g}
          selected={selected}
          setSelected={setSelected}
        />
      )}
    </QueryState>
  );
}

function GraphView({ id, g, selected, setSelected }) {
  const { nodes, edges, capped } = useMemo(() => {
    const linked = g.nodes.filter((n) => n.in + n.out > 0);
    const ranked = [...linked]
      .sort((a, b) => b.in + b.out - (a.in + a.out))
      .slice(0, MAX_NODES);
    const keep = new Set(ranked.map((n) => n.id));

    return {
      nodes: ranked,
      edges: g.edges.filter(
        (e) => keep.has(e.source) && keep.has(e.target)
      ),
      capped: linked.length > MAX_NODES,
    };
  }, [g]);

  const info = selected && g.nodes.find((n) => n.id === selected);
  const imports = selected
    ? g.edges.filter((e) => e.source === selected).map((e) => e.target)
    : [];
  const importedBy = selected
    ? g.edges.filter((e) => e.target === selected).map((e) => e.source)
    : [];

  if (nodes.length === 0)
    return (
      <div className="rounded-2xl border border-line bg-surface p-8 shadow-sm">
        <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-accent-soft text-2xl text-accent">
          ⌘
        </div>
        <h1 className="text-2xl font-bold tracking-tight text-ink">
          Dependencies
        </h1>
        <p className="mt-3 max-w-prose text-sm leading-6 text-muted">
          No imports between files in this repository were found. Dependency
          mapping currently understands Python, JavaScript and TypeScript.
        </p>
      </div>
    );

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <header>
        <div className="mb-3 inline-flex rounded-full bg-accent-soft px-3 py-1 text-xs font-semibold text-accent">
          REPOSITORY ARCHITECTURE
        </div>
        <h1 className="text-3xl font-bold tracking-tight text-ink">
          Dependencies
        </h1>
        <p className="mt-2 max-w-3xl text-sm leading-6 text-muted">
          Explore how files connect through imports. An arrow from A to B means
          A imports B. Bigger dots are imported by more files. This shows
          static imports only, not runtime behavior.
          {capped && ` Showing the ${MAX_NODES} most connected files.`}
        </p>
      </header>

      {g.cycles.length > 0 && (
        <div
          role="note"
          className="rounded-2xl border border-amber-200 bg-amber-50 p-5"
        >
          <div className="flex items-start gap-3">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-amber-100 font-bold text-amber-800">
              !
            </span>
            <div className="min-w-0">
              <h2 className="font-semibold text-amber-900">
                Circular imports found
              </h2>
              <p className="mt-1 text-sm text-amber-800">
                Some files import each other, creating dependency cycles.
              </p>
              <ul className="mt-3 space-y-2">
                {g.cycles.map((c, i) => (
                  <li
                    key={i}
                    className="break-all rounded-lg bg-white/70 px-3 py-2 font-mono text-xs text-amber-900"
                  >
                    {c.join(" ↔ ")}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_21rem]">
        <section className="min-w-0 overflow-hidden rounded-2xl border border-line bg-surface shadow-sm">
          <div className="border-b border-line px-5 py-4">
            <h2 className="font-semibold text-ink">Dependency graph</h2>
            <p className="mt-1 text-xs text-muted">
              Select a node to inspect its connections.
            </p>
          </div>
          <div className="min-h-[400px]">
            <Suspense
              fallback={
                <div className="flex min-h-[400px] items-center justify-center text-sm text-muted">
                  Loading dependency graph…
                </div>
              }
            >
              <DependencyGraph
                nodes={nodes}
                edges={edges}
                selected={selected}
                onSelect={setSelected}
              />
            </Suspense>
          </div>
          <div className="border-t border-line bg-paper px-5 py-3 text-xs text-muted">
            {nodes.length} connected files · {edges.length} import
            relationships
          </div>
        </section>

        <aside className="space-y-5">
          <section className="rounded-2xl border border-line bg-surface p-5 shadow-sm">
            <h2 className="font-semibold text-ink">File details</h2>

            {info ? (
              <div className="mt-4">
                <p className="break-all font-mono text-sm font-semibold text-accent">
                  {info.id}
                </p>
                <div className="mt-4 grid grid-cols-3 gap-2">
                  {[
                    ["Lines", info.lines],
                    ["Imports", info.out],
                    ["Imported by", info.in],
                  ].map(([label, value]) => (
                    <div key={label} className="rounded-xl bg-paper p-3">
                      <p className="text-lg font-bold tabular-nums text-ink">
                        {value}
                      </p>
                      <p className="mt-1 text-xs text-muted">{label}</p>
                    </div>
                  ))}
                </div>

                <Link
                  to={`/r/${id}/files?path=${encodeURIComponent(info.id)}`}
                  className="mt-4 inline-flex w-full justify-center rounded-xl bg-accent px-4 py-2.5 text-sm font-semibold text-white transition hover:brightness-110"
                >
                  Open source file →
                </Link>

                {[["Imports", imports], ["Imported by", importedBy]].map(
                  ([title, list]) =>
                    list.length > 0 && (
                      <div key={title} className="mt-5 border-t border-line pt-4">
                        <h3 className="mb-2 text-sm font-semibold text-ink">
                          {title} ({list.length})
                        </h3>
                        <ul className="max-h-48 space-y-1 overflow-auto">
                          {list.map((p) => (
                            <li key={p}>
                              <button
                                onClick={() => setSelected(p)}
                                className="w-full break-all rounded-lg px-2 py-2 text-left font-mono text-xs text-muted transition hover:bg-paper hover:text-accent"
                              >
                                {p}
                              </button>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )
                )}
              </div>
            ) : (
              <div className="mt-4 rounded-xl bg-paper p-5 text-center">
                <p className="text-2xl text-muted">⌖</p>
                <p className="mt-2 text-sm font-medium text-ink">
                  No file selected
                </p>
                <p className="mt-1 text-xs leading-5 text-muted">
                  Select a node in the graph to see its imports and incoming
                  dependencies.
                </p>
              </div>
            )}
          </section>

          {g.external.length > 0 && (
            <section className="rounded-2xl border border-line bg-surface p-5 shadow-sm">
              <div className="flex items-center justify-between gap-2">
                <h2 className="font-semibold text-ink">External packages</h2>
                <span className="rounded-full bg-accent-soft px-2.5 py-1 text-xs font-semibold text-accent">
                  {g.external.length}
                </span>
              </div>
              <p className="mt-1 text-xs text-muted">
                Third-party packages used by repository files.
              </p>
              <ul className="mt-4 max-h-72 space-y-2 overflow-auto">
                {g.external.slice(0, 25).map((e) => (
                  <li
                    key={e.name}
                    className="flex items-center justify-between gap-3 rounded-lg bg-paper px-3 py-2"
                  >
                    <span className="truncate font-mono text-xs font-medium text-ink">
                      {e.name}
                    </span>
                    <span className="shrink-0 text-xs text-muted">
                      {e.used_by} file{e.used_by === 1 ? "" : "s"}
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </aside>
      </div>
    </div>
  );
}
