import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import QueryState from "../components/QueryState.jsx";
import { getReadingOrder } from "../services/api.js";

export default function ReadingPath() {
  const { id } = useParams();
  const q = useQuery({ queryKey: ["reading", id], queryFn: () => getReadingOrder(id) });

  return (
    <QueryState q={q} empty={(d) => (d.order.length === 0 ? "No code files were found to build a reading path from." : null)}>
      {(d) => (
        <div className="max-w-2xl">
          <h1 className="text-2xl font-semibold">Reading path</h1>
          <p className="mb-8 mt-1 text-sm text-muted">{d.note}</p>
          <ol className="ml-3 border-l-2 border-accent/30">
            {d.order.map((o) => {
              const entry = o.reason.startsWith("Entry point");
              return (
                <li key={o.path} className="relative pb-6 pl-8">
                  <span
                    className={
                      "absolute -left-[13px] top-0 grid h-6 w-6 place-items-center rounded-full text-xs font-medium text-white " +
                      (entry ? "bg-ink" : "bg-accent")
                    }
                  >
                    {o.rank}
                  </span>
                  <Link to={`/r/${id}/files?path=${encodeURIComponent(o.path)}`} className="break-all font-mono text-sm text-accent hover:underline">
                    {o.path}
                  </Link>
                  <p className="mt-0.5 text-sm text-muted">{o.reason}</p>
                </li>
              );
            })}
          </ol>
        </div>
      )}
    </QueryState>
  );
}
