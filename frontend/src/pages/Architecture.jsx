
import { lazy, Suspense, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import QueryState from "../components/QueryState.jsx";
import { getGraph } from "../services/api.js";

const DependencyGraph = lazy(() => import("../components/DependencyGraph.jsx"));

const MAX_NODES = 300;

export default function Architecture() {
  const { id } = useParams();
  const q = useQuery({ queryKey: ["graph", id], queryFn: () => getGraph(id) });
  const [selected, setSelected] = useState(null);

  return (
    <QueryState q={q}>
      {(g) => <GraphView id={id} g={g} selected={selected} setSelected={setSelected} />}
    </QueryState>
  );
}

function GraphView({ id, g, selected, setSelected }) {
  const { nodes, edges, capped } = useMemo(() => {
    const linked = g.nodes.filter((n) => n.in + n.out > 0);
    const ranked = [...linked].sort((a, b) => b.in + b.out - (a.in + a.out)).slice(0, MAX_NODES);
    const keep = new Set(ranked.map((n) => n.id));
    return {
      nodes: ranked,
      edges: g.edges.filter((e) => keep.has(e.source) && keep.has(e.target)),
      capped: linked.length > MAX_NODES,
    };
  }, [g]);

  const info = selected && g.nodes.find((n) => n.id === selected);
  const imports = selected ? g.edges.filter((e) => e.source === selected).map((e) => e.target) : [];
  const importedBy = selected ? g.edges.filter((e) => e.target === selected).map((e) => e.source) : [];

  if (nodes.length === 0)
    return (
      <div>
        <h1 className="text-2xl font-semibold">Dependencies</h1>
        <p className="mt-3 max-w-prose text-muted">
          No imports between files in this repository were found. Dependency mapping currently understands Python,
          JavaScript and TypeScript.
        </p>
      </div>
    );

  return (
    <div className="space-y-4">
      <header>
        <h1 className="text-2xl font-semibold">Dependencies</h1>
        <p className="mt-1 text-sm text-muted">
          An arrow from A to B means A imports B. Bigger dots are imported by more files. This shows static imports only,
          not what happens at runtime.{capped && ` Showing the ${MAX_NODES} most connected files.`}
        </p>
      </header>

      {g.cycles.length > 0 && (
        <div role="note" className="rounded border border-line bg-surface p-3 text-sm">
          <p className="font-medium">Circular imports found</p>
          <ul className="mt-1 text-muted">
            {g.cycles.map((c, i) => <li key={i} className="font-mono">{c.join(" ↔ ")}</li>)}
          </ul>
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-[1fr_20rem]">
        <Suspense fallback={<div className="p-6 text-center">Loading dependency graph...</div>}>
          <DependencyGraph nodes={nodes} edges={edges} selected={selected} onSelect={setSelected} />
        </Suspense>
        <aside className="space-y-5 text-sm">
          {info ? (
            <section>
              <h2 className="break-all font-mono font-medium">{info.id}</h2>
              <p className="mt-1 text-muted">{info.lines} lines · imports {info.out} · imported by {info.in}</p>
              <Link to={`/r/${id}/files?path=${encodeURIComponent(info.id)}`} className="mt-2 inline-block text-accent underline">Open file</Link>
              {[["Imports", imports], ["Imported by", importedBy]].map(([title, list]) => list.length > 0 && (
                <div key={title} className="mt-3">
                  <h3 className="font-semibold">{title}</h3>
                  <ul>{list.map((p) => (
                    <li key={p}><button onClick={() => setSelected(p)} className="break-all text-left font-mono text-xs hover:underline">{p}</button></li>
                  ))}</ul>
                </div>
              ))}
            </section>
          ) : (
            <p className="text-muted">Select a file in the graph to see what it imports and what imports it.</p>
          )}
          {g.external.length > 0 && (
            <section>
              <h2 className="font-semibold">External packages</h2>
              <ul className="mt-1">
                {g.external.slice(0, 25).map((e) => (
                  <li key={e.name} className="flex justify-between gap-3">
                    <span className="truncate font-mono text-xs">{e.name}</span>
                    <span className="text-muted">{e.used_by} file{e.used_by === 1 ? "" : "s"}</span>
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
