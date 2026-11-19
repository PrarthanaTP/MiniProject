import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import Navbar from "../components/Navbar.jsx";
import { createFromGithub, createFromZip, errorMessage } from "../services/api.js";

const OUTPUTS = [
  ["Overview", "What the project is, its tech stack, and how the folders are organized."],
  ["File explorer", "Browse every file with its functions, classes and imports beside the code."],
  ["Dependency map", "Which files import which, with circular imports flagged."],
  ["Reading path", "The order to read files in, starting from the entry points."],
  ["Questions", "Ask in plain language. Each answer links to the lines it came from."],
];

export default function Home() {
  const navigate = useNavigate();
  const [mode, setMode] = useState("github");
  const [url, setUrl] = useState("");
  const [file, setFile] = useState(null);

  const start = useMutation({
    mutationFn: () => (mode === "github" ? createFromGithub(url.trim()) : createFromZip(file)),
    onSuccess: (data) => navigate(`/r/${data.id}`),
  });
  const ready = mode === "github" ? url.trim().length > 0 : Boolean(file);

  const tab = (key, label) => (
    <button
      type="button"
      role="tab"
      aria-selected={mode === key}
      onClick={() => setMode(key)}
      className={"px-4 py-2 text-sm font-medium " + (mode === key ? "border-b-2 border-accent text-ink" : "text-muted")}
    >
      {label}
    </button>
  );

  return (
    <div className="min-h-full">
      <Navbar />
      <main className="mx-auto max-w-3xl px-5 py-14 md:py-20">
        <h1 className="text-4xl font-semibold leading-tight tracking-tight md:text-5xl">
          Find your way around a codebase in minutes
        </h1>
        <p className="mt-5 max-w-xl text-lg text-muted">
          Give it a public GitHub repository or a ZIP of source code. You get a map of the project, a reading order, and
          answers that point to the exact lines.
        </p>

        <form
          className="mt-10 rounded border border-line bg-surface"
          onSubmit={(e) => { e.preventDefault(); if (ready && !start.isPending) start.mutate(); }}
        >
          <div role="tablist" className="flex border-b border-line px-2">
            {tab("github", "GitHub URL")}
            {tab("zip", "Upload ZIP")}
          </div>
          <div className="p-5">
            {mode === "github" ? (
              <label className="block">
                <span className="mb-1 block text-sm font-medium">Repository URL</span>
                <input
                  value={url}
                  onChange={(e) => setUrl(e.target.value)}
                  placeholder="https://github.com/owner/name"
                  className="w-full rounded border border-line bg-paper px-3 py-2"
                />
                <span className="mt-1 block text-sm text-muted">Public repositories only.</span>
              </label>
            ) : (
              <label className="block">
                <span className="mb-1 block text-sm font-medium">ZIP file</span>
                <input
                  type="file"
                  accept=".zip,application/zip"
                  onChange={(e) => setFile(e.target.files?.[0] ?? null)}
                  className="w-full rounded border border-dashed border-line bg-paper px-3 py-3 text-sm"
                />
                <span className="mt-1 block text-sm text-muted">Your code is analyzed on the server and never run.</span>
              </label>
            )}
            {start.isError && <p role="alert" className="mt-3 text-bad">{errorMessage(start.error)}</p>}
            <button
              type="submit"
              disabled={!ready || start.isPending}
              className="mt-5 rounded bg-accent px-5 py-2.5 font-medium text-white disabled:opacity-50"
            >
              {start.isPending ? "Starting…" : "Analyze repository"}
            </button>
          </div>
        </form>

        <dl className="mt-14 divide-y divide-line border-y border-line">
          {OUTPUTS.map(([term, text]) => (
            <div key={term} className="grid gap-1 py-3 md:grid-cols-[11rem_1fr]">
              <dt className="font-medium">{term}</dt>
              <dd className="text-muted">{text}</dd>
            </div>
          ))}
        </dl>
      </main>
    </div>
  );
}
