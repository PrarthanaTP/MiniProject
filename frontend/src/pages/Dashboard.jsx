import { Link, NavLink, Outlet, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import Navbar from "../components/Navbar.jsx";
import ProgressStepper from "../components/ProgressStepper.jsx";
import { errorMessage, getStatus } from "../services/api.js";

const NAV = [
  ["overview", "Overview"],
  ["files", "Files"],
  ["architecture", "Dependencies"],
  ["reading-path", "Reading path"],
  ["ask", "Ask a question"],
];

export default function Dashboard() {
  const { id } = useParams();
  const q = useQuery({
    queryKey: ["status", id],
    queryFn: () => getStatus(id),
    staleTime: 0,
    refetchInterval: (query) => (["done", "failed"].includes(query.state.data?.status) ? false : 1500),
  });
  const s = q.data;

  const center = (body) => (
    <div className="min-h-full">
      <Navbar>{s?.name}</Navbar>
      <main className="mx-auto max-w-xl px-5 py-16">{body}</main>
    </div>
  );

  if (q.isError)
    return center(
      <>
        <p role="alert" className="text-bad">{errorMessage(q.error)}</p>
        <Link to="/" className="mt-4 inline-block text-accent underline">Back to start</Link>
      </>
    );
  if (!s) return center(<p className="text-muted">Loading…</p>);
  if (s.status === "failed")
    return center(
      <>
        <h1 className="text-2xl font-semibold">This repository could not be analyzed</h1>
        <p role="alert" className="mt-3 text-bad">{s.error}</p>
        <Link to="/" className="mt-6 inline-block rounded bg-accent px-4 py-2 font-medium text-white">Try another repository</Link>
      </>
    );
  if (s.status !== "done")
    return center(
      <>
        <h1 className="mb-6 text-2xl font-semibold">Analyzing {s.name}</h1>
        <ProgressStepper stage={s.stage} />
        <p className="mt-6 text-sm text-muted">Large repositories can take a few minutes. You can leave this page open.</p>
      </>
    );

  return (
    <div className="flex min-h-full flex-col">
      <Navbar>{s.name}</Navbar>
      <div className="flex min-h-0 flex-1 flex-col md:flex-row">
        <nav aria-label="Sections" className="flex shrink-0 gap-1 overflow-x-auto border-b border-line bg-surface p-3 md:w-56 md:flex-col md:border-b-0 md:border-r">
          {NAV.map(([to, label]) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                "whitespace-nowrap rounded px-3 py-2 text-sm " + (isActive ? "bg-accent-soft font-medium text-accent" : "hover:bg-paper")
              }
            >
              {label}
            </NavLink>
          ))}
        </nav>
        <main className="min-w-0 flex-1 px-3 py-5 md:px-4 md:py-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
