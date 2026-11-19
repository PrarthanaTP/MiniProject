import { useEffect, useMemo, useState } from "react";
import { ancestors, buildTree, sortedChildren } from "../utils/tree.js";

export default function FileExplorer({ files, selected, onSelect }) {
  const tree = useMemo(() => buildTree(files), [files]);
  const [open, setOpen] = useState(() => new Set(selected ? ancestors(selected) : []));
  const [filter, setFilter] = useState("");

  useEffect(() => {
    if (selected) setOpen((prev) => new Set([...prev, ...ancestors(selected)]));
  }, [selected]);

  const toggle = (path) =>
    setOpen((prev) => {
      const next = new Set(prev);
      next.has(path) ? next.delete(path) : next.add(path);
      return next;
    });

  const q = filter.trim().toLowerCase();
  const matches = q ? files.filter((f) => f.path.toLowerCase().includes(q)).slice(0, 100) : null;

  const row = "flex w-full items-center gap-1 rounded px-2 py-1 text-left text-sm hover:bg-accent-soft";

  const renderNode = (node, depth) => {
    const isOpen = open.has(node.path);
    if (node.file) {
      return (
        <button
          key={node.path}
          className={`${row} ${selected === node.path ? "bg-accent-soft font-medium" : ""}`}
          style={{ paddingLeft: 8 + depth * 14 + 14 }}
          onClick={() => onSelect(node.path)}
        >
          <span className="truncate">{node.name}</span>
        </button>
      );
    }
    return (
      <div key={node.path}>
        <button className={row} style={{ paddingLeft: 8 + depth * 14 }} onClick={() => toggle(node.path)} aria-expanded={isOpen}>
          <span className="w-3 text-muted">{isOpen ? "▾" : "▸"}</span>
          <span className="truncate">{node.name}</span>
        </button>
        {isOpen && sortedChildren(node).map((c) => renderNode(c, depth + 1))}
      </div>
    );
  };

  return (
    <div className="flex h-full flex-col">
      <input
        type="search"
        value={filter}
        onChange={(e) => setFilter(e.target.value)}
        placeholder="Filter files"
        aria-label="Filter files"
        className="m-2 rounded border border-line bg-paper px-2 py-1.5 text-sm"
      />
      <div className="min-h-0 flex-1 overflow-auto pb-2">
        {matches
          ? matches.length === 0
            ? <p className="px-3 py-2 text-sm text-muted">No files match “{filter}”.</p>
            : matches.map((f) => (
                <button key={f.path} className={`${row} ${selected === f.path ? "bg-accent-soft font-medium" : ""}`} onClick={() => onSelect(f.path)}>
                  <span className="truncate" title={f.path}>{f.path}</span>
                </button>
              ))
          : sortedChildren(tree).map((c) => renderNode(c, 0))}
      </div>
    </div>
  );
}
