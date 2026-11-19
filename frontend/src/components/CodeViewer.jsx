import { useEffect, useMemo } from "react";

const KIND_LABEL = { function: "fn", class: "class", method: "method", interface: "type" };

export default function CodeViewer({ file, start, end, onOpen, onJump }) {
  const lines = useMemo(() => file.content.split("\n"), [file.content]);
  const last = end ?? start;

  useEffect(() => {
    if (start) document.getElementById(`L${start}`)?.scrollIntoView({ block: "center" });
  }, [file.path, start]);

  const list = (title, items, onClick) =>
    items.length > 0 && (
      <section>
        <h3 className="mb-1 text-sm font-semibold">{title}</h3>
        <ul className="space-y-0.5">
          {items.map((it) => (
            <li key={it.key}>
              <button onClick={() => onClick(it)} className="w-full truncate rounded px-1 py-0.5 text-left text-sm hover:bg-accent-soft" title={it.title}>
                {it.label}
              </button>
            </li>
          ))}
        </ul>
      </section>
    );

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex items-baseline justify-between gap-4 border-b border-line px-4 py-2">
        <span className="truncate font-mono text-sm" title={file.path}>{file.path}</span>
        <span className="shrink-0 text-sm text-muted">{file.language ?? "text"} · {file.lines} lines</span>
      </div>
      <div className="flex min-h-0 flex-1 flex-col xl:flex-row">
        <div className="min-h-0 flex-1 overflow-auto bg-surface py-2 font-mono text-[13px] leading-6">
          {lines.map((text, i) => {
            const n = i + 1;
            const hit = start && n >= start && n <= last;
            return (
              <div id={`L${n}`} key={n} className={"flex " + (hit ? "bg-mark" : "")}>
                <span className="w-14 shrink-0 select-none pr-3 text-right text-muted">{n}</span>
                <span className="whitespace-pre pr-6">{text || " "}</span>
              </div>
            );
          })}
        </div>
        <aside className="max-h-64 w-full shrink-0 space-y-4 overflow-auto border-t border-line bg-paper p-3 xl:max-h-none xl:w-64 xl:border-l xl:border-t-0">
          {list("Functions and classes", file.symbols.map((s) => ({ key: `${s.name}${s.start_line}`, label: `${KIND_LABEL[s.kind] ?? s.kind} ${s.name}`, title: `line ${s.start_line}`, line: s.start_line, end: s.end_line })), (s) => onJump(s.line, s.end))}
          {list("Imports from this repo", file.imports.map((p) => ({ key: p, label: p, title: p, path: p })), (i) => onOpen(i.path))}
          {list("Imported by", file.imported_by.map((p) => ({ key: p, label: p, title: p, path: p })), (i) => onOpen(i.path))}
          {file.external.length > 0 && (
            <section>
              <h3 className="mb-1 text-sm font-semibold">External packages</h3>
              <p className="text-sm text-muted">{file.external.join(", ")}</p>
            </section>
          )}
        </aside>
      </div>
    </div>
  );
}
