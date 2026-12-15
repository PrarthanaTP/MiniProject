
import { Link, NavLink, Outlet, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import Navbar from "../components/Navbar.jsx";
import ProgressStepper from "../components/ProgressStepper.jsx";
import { errorMessage, getStatus } from "../services/api.js";

const NAV = [
  ["overview", "Overview", "◈"],
  ["files", "Files", "▤"],
  ["architecture", "Dependencies", "⌘"],
  ["reading-path", "Reading path", "☷"],
  ["ask", "Ask a question", "✳"],
];

export default function Dashboard() {
  const { id } = useParams();

  const q = useQuery({
    queryKey: ["status", id],
    queryFn: () => getStatus(id),
    staleTime: 0,
    refetchInterval: (query) =>
      ["done", "failed"].includes(query.state.data?.status) ? false : 1500,
  });

  const s = q.data;

  const center = (body) => (
    <div className="min-h-full bg-paper">
      <Navbar>{s?.name || "Repository"}</Navbar>
      <main className="mx-auto max-w-2xl px-5 py-16">{body}</main>
    </div>
  );

  if (q.isError)
    return center(
      <>
        <div className="rounded-2xl border border-line bg-surface p-7 shadow-sm">
          <h1 className="text-xl font-semibold">Unable to load repository</h1>
          <p role="alert" className="mt-3 text-sm text-bad">
            {errorMessage(q.error)}
          </p>
          <Link to="/" className="mt-5 inline-block text-sm font-semibold text-accent hover:underline">
            ← Back to start
          </Link>
        </div>
      </>
    );

  if (!s) return center(<p className="text-muted">Loading repository…</p>);

  if (s.status === "failed")
    return center(
      <div className="rounded-2xl border border-line bg-surface p-7 shadow-sm">
        <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-red-50 text-2xl text-bad">
          !
        </div>
        <h1 className="text-2xl font-bold tracking-tight">
          Repository analysis failed
        </h1>
        <p role="alert" className="mt-3 text-sm leading-6 text-bad">
          {s.error}
        </p>
        <Link
          to="/"
          className="mt-6 inline-flex rounded-xl bg-accent px-5 py-3 text-sm font-semibold text-white transition hover:brightness-110"
        >
          Try another repository
        </Link>
      </div>
    );

  if (s.status !== "done")
    return center(
      <div className="rounded-2xl border border-line bg-surface p-7 shadow-sm">
        <div className="mb-5 inline-flex rounded-full bg-accent-soft px-3 py-1 text-xs font-semibold text-accent">
          ANALYSIS IN PROGRESS
        </div>
        <h1 className="mb-3 text-2xl font-bold tracking-tight">
          Analyzing {s.name}
        </h1>
        <p className="mb-7 text-sm leading-6 text-muted">
          We're scanning your repository and building its onboarding overview.
        </p>
        <ProgressStepper stage={s.stage} />
        <p className="mt-6 text-xs leading-5 text-muted">
          Large repositories can take a few minutes. Keep this page open while
          analysis is running.
        </p>
      </div>
    );

  return (
    <div className="flex min-h-full flex-col bg-paper">
      <Navbar>
        <span className="inline-flex items-center gap-2">
          <span className="h-2 w-2 rounded-full bg-green-400" />
          {s.name}
        </span>
      </Navbar>

      <div className="flex min-h-0 flex-1 flex-col md:flex-row">
        <aside className="shrink-0 border-b border-line bg-surface md:w-64 md:border-b-0 md:border-r">
          <div className="border-b border-line px-5 py-5">
            <p className="text-xs font-semibold uppercase tracking-widest text-muted">
              Workspace
            </p>
            <p className="mt-2 truncate text-sm font-semibold text-ink">
              {s.name}
            </p>
            <div className="mt-3 inline-flex items-center gap-2 rounded-full bg-green-50 px-2.5 py-1 text-xs font-medium text-ok">
              <span className="h-1.5 w-1.5 rounded-full bg-green-500" />
              Analysis complete
            </div>
          </div>

          <nav aria-label="Sections" className="flex gap-1 overflow-x-auto p-3 md:flex-col">
            <p className="hidden px-3 pb-2 pt-1 text-xs font-semibold uppercase tracking-wider text-muted md:block">
              Repository tools
            </p>

            {NAV.map(([to, label, symbol]) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) =>
                  "flex shrink-0 items-center gap-3 rounded-xl px-3 py-3 text-sm font-medium transition " +
                  (isActive
                    ? "bg-accent-soft text-accent shadow-sm"
                    : "text-muted hover:bg-paper hover:text-ink")
                }
              >
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-paper text-base">
                  {symbol}
                </span>
                {label}
              </NavLink>
            ))}
          </nav>

          <div className="hidden border-t border-line p-5 md:block">
            <Link
              to="/"
              className="text-sm font-medium text-muted transition hover:text-accent"
            >
              ← Analyze another repository
            </Link>
          </div>
        </aside>

        <main className="min-w-0 flex-1 px-3 py-5 md:px-4 md:py-6">
          <div className="mx-auto w-full max-w-7xl">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}