const STAGES = [
  ["loading", "Fetching the code"],
  ["scanning", "Scanning files"],
  ["parsing", "Reading functions and classes"],
  ["graphing", "Mapping dependencies"],
  ["embedding", "Indexing for questions"],
  ["summarizing", "Writing the overview"],
];

export default function ProgressStepper({ stage }) {
  const current = Math.max(0, STAGES.findIndex(([key]) => key === stage));
  return (
    <ol className="space-y-3" aria-label="Analysis progress">
      {STAGES.map(([key, label], i) => {
        const state = i < current ? "done" : i === current ? "active" : "todo";
        return (
          <li key={key} className="flex items-center gap-3" aria-current={state === "active" ? "step" : undefined}>
            <span
              className={
                "grid h-6 w-6 place-items-center rounded-full text-xs font-medium " +
                (state === "done"
                  ? "bg-ok text-white"
                  : state === "active"
                  ? "bg-accent text-white"
                  : "border border-line text-muted")
              }
            >
              {state === "done" ? "✓" : i + 1}
            </span>
            <span className={state === "todo" ? "text-muted" : "font-medium"}>{label}</span>
            {state === "active" && <span className="text-sm text-muted">In progress</span>}
          </li>
        );
      })}
    </ol>
  );
}
