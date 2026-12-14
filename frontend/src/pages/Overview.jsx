
import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import ReactMarkdown from "react-markdown";
import QueryState from "../components/QueryState.jsx";
import { getOverview } from "../services/api.js";
import { langColor } from "../utils/colors.js";

export default function Overview() {
  const { id } = useParams();
  const q = useQuery({
    queryKey: ["overview", id],
    queryFn: () => getOverview(id),
  });

  return (
    <QueryState q={q}>
      {(d) => (
        <div className="mx-auto max-w-6xl space-y-8">
          <header>
            <div className="mb-3 inline-flex items-center gap-2 rounded-full bg-accent-soft px-3 py-1 text-xs font-semibold text-accent">
              <span className="h-1.5 w-1.5 rounded-full bg-accent" />
              REPOSITORY OVERVIEW
            </div>

            <h1 className="break-words text-3xl font-bold tracking-tight text-ink md:text-4xl">
              {d.name}
            </h1>
            <p className="mt-2 text-sm text-muted">
              Explore the structure, technologies, and important starting
              points of this codebase.
            </p>
          </header>

          <section aria-label="Repository statistics">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              {[
                ["Total files", d.stats.files, "▤"],
                ["Folders", d.stats.folders, "▱"],
                ["Lines of code", d.stats.lines, "⌘"],
              ].map(([label, value, symbol]) => (
                <div
                  key={label}
                  className="rounded-2xl border border-line bg-surface p-5 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md"
                >
                  <div className="flex items-center justify-between">
                    <p className="text-sm font-medium text-muted">{label}</p>
                    <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-accent-soft text-xl text-accent">
                      {symbol}
                    </span>
                  </div>
                  <p className="mt-4 text-3xl font-bold tracking-tight text-ink">
                    {(value ?? 0).toLocaleString()}
                  </p>
                </div>
              ))}
            </div>
          </section>

          {d.languages.length > 0 && (
            <section className="rounded-2xl border border-line bg-surface p-6 shadow-sm">
              <div className="mb-5">
                <h2 className="text-lg font-semibold text-ink">
                  Languages and technologies
                </h2>
                <p className="mt-1 text-sm text-muted">
                  Programming language distribution across the repository.
                </p>
              </div>

              <div className="flex h-3 overflow-hidden rounded-full bg-line">
                {d.languages.map((l) => (
                  <div
                    key={l.name}
                    style={{
                      width: `${l.percent}%`,
                      background: langColor(l.name),
                    }}
                    title={`${l.name} ${l.percent}%`}
                  />
                ))}
              </div>

              <ul className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {d.languages.map((l) => (
                  <li
                    key={l.name}
                    className="flex items-center justify-between rounded-xl bg-paper px-4 py-3"
                  >
                    <span className="flex items-center gap-2 text-sm font-medium text-ink">
                      <span
                        className="h-3 w-3 rounded-full"
                        style={{ background: langColor(l.name) }}
                      />
                      {l.name}
                    </span>
                    <span className="text-sm font-semibold tabular-nums text-muted">
                      {l.percent}%
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          )}

          <section className="rounded-2xl border border-line bg-surface p-6 shadow-sm md:p-8">
            <div className="mb-5 flex items-center gap-3">
              <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-accent-soft text-xl text-accent">
                ✳
              </span>
              <div>
                <h2 className="text-lg font-semibold text-ink">
                  AI-generated project overview
                </h2>
                <p className="text-xs text-muted">
                  Understanding the purpose and structure of this codebase
                </p>
              </div>
            </div>

            <div className="md">
              <ReactMarkdown>{d.overview}</ReactMarkdown>
            </div>
          </section>

          {d.entry_points?.length > 0 && (
            <section className="rounded-2xl border border-line bg-surface p-6 shadow-sm">
              <div className="mb-5">
                <h2 className="text-lg font-semibold text-ink">
                  Likely entry points
                </h2>
                <p className="mt-1 text-sm text-muted">
                  These are suggested starting files based on file names and
                  code patterns.
                </p>
              </div>

              <ul className="space-y-3">
                {d.entry_points.map((e) => (
                  <li
                    key={e.path}
                    className="rounded-xl border border-line bg-paper p-4 transition hover:border-accent"
                  >
                    <Link
                      to={`/r/${id}/files?path=${encodeURIComponent(e.path)}`}
                      className="break-all font-mono text-sm font-semibold text-accent hover:underline"
                    >
                      {e.path}
                    </Link>
                    <p className="mt-2 text-sm leading-6 text-muted">
                      {e.reason}
                    </p>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      )}
    </QueryState>
  );
}
