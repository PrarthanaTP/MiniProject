
import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import QueryState from "../components/QueryState.jsx";
import { getReadingOrder } from "../services/api.js";

export default function ReadingPath() {
  const { id } = useParams();

  const q = useQuery({
    queryKey: ["reading", id],
    queryFn: () => getReadingOrder(id),
  });

  return (
    <QueryState
      q={q}
      empty={(d) =>
        d.order.length === 0
          ? "No code files were found to build a reading path from."
          : null
      }
    >
      {(d) => {
        const entryCount = d.order.filter((o) =>
          o.reason.startsWith("Entry point")
        ).length;

        return (
          <div className="mx-auto max-w-4xl space-y-6">
            <div>
              <div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-accent">
                <span className="h-2 w-2 rounded-full bg-accent" />
                Repository guide
              </div>

              <h1 className="text-2xl font-bold tracking-tight">
                Recommended reading path
              </h1>

              <p className="mt-2 max-w-2xl text-sm leading-6 text-muted">
                Follow this suggested order to understand the repository
                step by step. Start with the entry point and then explore
                the connected modules.
              </p>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="rounded-xl border border-border bg-panel p-4">
                <p className="text-sm text-muted">Files to explore</p>
                <p className="mt-1 text-2xl font-bold tabular-nums">
                  {d.order.length}
                </p>
              </div>

              <div className="rounded-xl border border-border bg-panel p-4">
                <p className="text-sm text-muted">Entry points</p>
                <p className="mt-1 text-2xl font-bold tabular-nums">
                  {entryCount}
                </p>
              </div>
            </div>

            <div className="rounded-xl border border-border bg-panel p-5 sm:p-6">
              <div className="mb-6">
                <h2 className="text-base font-semibold">
                  Reading sequence
                </h2>
                <p className="mt-1 text-sm text-muted">
                  Select any file to open it in the repository explorer.
                </p>
              </div>

              <ol className="space-y-0">
                {d.order.map((o, index) => {
                  const entry = o.reason.startsWith("Entry point");

                  return (
                    <li key={o.path} className="relative flex gap-4 pb-7 last:pb-0">
                      <div className="flex flex-col items-center">
                        <span
                          className={
                            "z-10 grid h-9 w-9 shrink-0 place-items-center rounded-full text-sm font-bold " +
                            (entry
                              ? "bg-ink text-white"
                              : "bg-accent-soft text-accent")
                          }
                        >
                          {o.rank}
                        </span>

                        {index !== d.order.length - 1 && (
                          <span className="mt-1 min-h-8 w-px flex-1 bg-border" />
                        )}
                      </div>

                      <div className="min-w-0 flex-1 pb-2">
                        <div className="mb-2 flex flex-wrap items-center gap-2">
                          <span className="text-xs font-medium text-muted">
                            STEP {o.rank}
                          </span>

                          {entry && (
                            <span className="rounded-full bg-accent-soft px-2 py-1 text-xs font-semibold text-accent">
                              Entry point
                            </span>
                          )}
                        </div>

                        <Link
                          to={`/r/${id}/files?path=${encodeURIComponent(o.path)}`}
                          className="inline-flex max-w-full items-center gap-2 break-all font-mono text-sm font-semibold text-accent hover:underline"
                        >
                          {o.path}
                          <span className="shrink-0 font-sans text-xs">↗</span>
                        </Link>

                        <p className="mt-2 text-sm leading-6 text-muted">
                          {o.reason}
                        </p>
                      </div>
                    </li>
                  );
                })}
              </ol>
            </div>

            <div className="rounded-xl border border-border bg-panel p-4">
              <div className="flex items-start gap-3">
                <span className="text-xl">💡</span>
                <div>
                  <h3 className="text-sm font-semibold">
                    Tip for understanding the codebase
                  </h3>
                  <p className="mt-1 text-sm leading-6 text-muted">
                    Open each file in the suggested order. Pay attention to
                    imports, function calls, and how different modules
                    communicate with one another.
                  </p>
                </div>
              </div>
            </div>
          </div>
        );
      }}
    </QueryState>
  );
}
