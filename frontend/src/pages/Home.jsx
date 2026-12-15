
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import Navbar from "../components/Navbar.jsx";
import { createFromGithub, createFromZip, errorMessage } from "../services/api.js";

const OUTPUTS = [
  {
    number: "01",
    icon: "◈",
    title: "Project overview",
    description: "Understand the purpose, technology stack and structure of any repository.",
  },
  {
    number: "02",
    icon: "⌘",
    title: "File explorer",
    description: "Explore files, functions, classes and imports alongside source code.",
  },
  {
    number: "03",
    icon: "⌘",
    title: "Dependency map",
    description: "Visualize relationships between files and identify circular dependencies.",
  },
  {
    number: "04",
    icon: "↗",
    title: "Reading path",
    description: "Follow a recommended reading order starting from important entry points.",
  },
  {
    number: "05",
    icon: "✳",
    title: "AI code assistant",
    description: "Ask questions in plain language and get answers with source references.",
  },
];

export default function Home() {
  const navigate = useNavigate();
  const [mode, setMode] = useState("github");
  const [url, setUrl] = useState("");
  const [file, setFile] = useState(null);

  const start = useMutation({
    mutationFn: () =>
      mode === "github"
        ? createFromGithub(url.trim())
        : createFromZip(file),
    onSuccess: (data) => navigate(`/r/${data.id}`),
  });

  const ready = mode === "github" ? url.trim().length > 0 : Boolean(file);
  
  return (
    <div className="min-h-full bg-paper">
      <Navbar />

      <main className="mx-auto max-w-6xl px-5 pb-20 pt-14 md:px-8 md:pt-20">

        {/* Hero section */}
        <section className="mx-auto max-w-3xl text-center">
          <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-line bg-white px-4 py-2 text-sm font-medium text-accent shadow-sm">
            <span className="h-2 w-2 rounded-full bg-ok" />
            AI-powered codebase understanding
          </div>

          <h1 className="text-4xl font-bold leading-tight tracking-tight text-ink md:text-6xl">
            Understand any codebase.
            <span className="mt-2 block text-accent">
              Start building faster.
            </span>
          </h1>

          <p className="mx-auto mt-6 max-w-2xl text-base leading-7 text-muted md:text-lg">
            Onboard to unfamiliar repositories with AI-powered project
            analysis, dependency visualization, guided reading paths
            and an intelligent code assistant.
          </p>
        </section>

        {/* Upload section */}
        <section className="mx-auto mt-12 max-w-2xl">
          <div className="overflow-hidden rounded-2xl border border-line bg-white shadow-lg shadow-slate-900/5">

            <div className="border-b border-line bg-slate-50 px-6 py-5">
              <h2 className="text-lg font-semibold text-ink">
                Analyze your repository
              </h2>
              <p className="mt-1 text-sm text-muted">
                Start with a public GitHub repository or upload a ZIP file.
              </p>
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (ready && !start.isPending) start.mutate();
              }}
              className="p-6"
            >
              <div
                role="tablist"
                aria-label="Repository source"
                className="mb-6 grid grid-cols-2 rounded-xl bg-slate-100 p-1"
              >
                <button
                  type="button"
                  role="tab"
                  aria-selected={mode === "github"}
                  onClick={() => {
                    setMode("github");
                    start.reset();
                  }}
                  className={`rounded-lg px-4 py-3 text-sm font-semibold transition ${
                    mode === "github"
                      ? "bg-white text-accent shadow-sm"
                      : "text-muted hover:text-ink"
                  }`}
                >
                  GitHub URL
                </button>

                <button
                  type="button"
                  role="tab"
                  aria-selected={mode === "zip"}
                  onClick={() => {
                    setMode("zip");
                    start.reset();
                  }}
                  className={`rounded-lg px-4 py-3 text-sm font-semibold transition ${
                    mode === "zip"
                      ? "bg-white text-accent shadow-sm"
                      : "text-muted hover:text-ink"
                  }`}
                >
                  Upload ZIP
                </button>
              </div>

              {mode === "github" ? (
                <label className="block">
                  <span className="mb-2 block text-sm font-semibold text-ink">
                    GitHub repository URL
                  </span>
                  <input
                    type="url"
                    value={url}
                    onChange={(e) => setUrl(e.target.value)}
                    placeholder="https://github.com/owner/repository"
                    className="w-full rounded-xl border border-line bg-paper px-4 py-3 text-sm outline-none transition focus:border-accent focus:ring-2 focus:ring-accent/15"
                  />
                  <span className="mt-2 block text-xs text-muted">
                    Public GitHub repositories are supported.
                  </span>
                </label>
              ) : (
                <label className="block">
                  <span className="mb-2 block text-sm font-semibold text-ink">
                    Choose your repository ZIP
                  </span>
                  <div className="rounded-xl border-2 border-dashed border-line bg-paper px-5 py-8 text-center transition hover:border-accent">
                    <div className="mb-3 text-3xl text-accent">⇧</div>
                    <input
                      type="file"
                      accept=".zip,application/zip"
                      onChange={(e) => {
                        setFile(e.target.files?.[0] ?? null);
                        start.reset();
                      }}
                      className="w-full text-sm text-muted file:mr-3 file:rounded-lg file:border-0 file:bg-accent-soft file:px-4 file:py-2 file:font-semibold file:text-accent"
                    />
                    <p className="mt-3 text-xs text-muted">
                      {file
                        ? `Selected: ${file.name}`
                        : "Select a ZIP archive from your computer."}
                    </p>
                  </div>
                  <span className="mt-2 block text-xs text-muted">
                    Source code is analyzed, not executed.
                  </span>
                </label>
              )}

              {start.isError && (
                <p
                  role="alert"
                  className="mt-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-bad"
                >
                  {errorMessage(start.error)}
                </p>
              )}

              <button
                type="submit"
                disabled={!ready || start.isPending}
                className="mt-6 w-full rounded-xl bg-accent px-5 py-3.5 text-sm font-semibold text-white shadow-md shadow-blue-900/10 transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {start.isPending
                  ? "Starting analysis..."
                  : "Analyze repository →"}
              </button>

              <p className="mt-3 text-center text-xs text-muted">
                Your codebase onboarding starts here.
              </p>
            </form>
          </div>
        </section>

        {/* Features section */}
        <section className="mt-24">
          <div className="mb-9 text-center">
            <p className="text-sm font-semibold uppercase tracking-widest text-accent">
              Everything in one place
            </p>
            <h2 className="mt-3 text-3xl font-bold tracking-tight text-ink">
              Explore your codebase with confidence
            </h2>
            <p className="mt-3 text-sm text-muted md:text-base">
              All the essential insights you need to understand an unfamiliar project.
            </p>
          </div>

          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {OUTPUTS.map((item) => (
              <article
                key={item.number}
                className="group rounded-2xl border border-line bg-white p-6 shadow-sm transition duration-200 hover:-translate-y-1 hover:border-accent/40 hover:shadow-lg"
              >
                <div className="mb-5 flex items-center justify-between">
                  <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-accent-soft text-xl font-bold text-accent">
                    {item.icon}
                  </div>
                  <span className="text-xs font-semibold tracking-widest text-slate-400">
                    {item.number}
                  </span>
                </div>

                <h3 className="text-lg font-semibold text-ink">
                  {item.title}
                </h3>

                <p className="mt-2 text-sm leading-6 text-muted">
                  {item.description}
                </p>
              </article>
            ))}
          </div>
        </section>

        {/* Footer note */}
        <footer className="mt-20 border-t border-line pt-7 text-center">
          <p className="text-sm text-muted">
            AI Codebase Onboarding Assistant · Understand repositories. Build with confidence.
          </p>
        </footer>
      </main>
    </div>
  );
}
