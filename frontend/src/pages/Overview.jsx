import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import ReactMarkdown from "react-markdown";
import QueryState from "../components/QueryState.jsx";
import { getOverview } from "../services/api.js";
import { langColor } from "../utils/colors.js";

export default function Overview() {
  const { id } = useParams();
  const q = useQuery({ queryKey: ["overview", id], queryFn: () => getOverview(id) });

  return (
    <QueryState q={q}>
      {(d) => (
        <div className="space-y-8">
          <header>
            <h1 className="text-3xl font-semibold tracking-tight">{d.name}</h1>
            <dl className="mt-4 flex flex-wrap gap-x-10 gap-y-2">
              {[["Files", d.stats.files], ["Folders", d.stats.folders], ["Lines", d.stats.lines]].map(([k, v]) => (
                <div key={k}>
                  <dt className="text-sm text-muted">{k}</dt>
                  <dd className="text-xl font-medium">{(v ?? 0).toLocaleString()}</dd>
                </div>
              ))}
            </dl>
          </header>

          {d.languages.length > 0 && (
            <section aria-label="Languages">
              <div className="flex h-2 overflow-hidden rounded bg-line">
                {d.languages.map((l) => (
                  <div key={l.name} style={{ width: `${l.percent}%`, background: langColor(l.name) }} title={`${l.name} ${l.percent}%`} />
                ))}
              </div>
              <ul className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-sm">
                {d.languages.map((l) => (
                  <li key={l.name} className="flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-full" style={{ background: langColor(l.name) }} />
                    {l.name} <span className="text-muted">{l.percent}%</span>
                  </li>
                ))}
              </ul>
            </section>
          )}

          <div className="md"><ReactMarkdown>{d.overview}</ReactMarkdown></div>

          {d.entry_points?.length > 0 && (
            <section>
              <h2 className="mb-2 text-lg font-semibold">Likely entry points</h2>
              <p className="mb-3 text-sm text-muted">These are guesses based on file names and code patterns.</p>
              <ul className="divide-y divide-line border-y border-line">
                {d.entry_points.map((e) => (
                  <li key={e.path} className="py-2">
                    <Link to={`/r/${id}/files?path=${encodeURIComponent(e.path)}`} className="font-mono text-sm text-accent hover:underline">{e.path}</Link>
                    <p className="text-sm text-muted">{e.reason}</p>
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
