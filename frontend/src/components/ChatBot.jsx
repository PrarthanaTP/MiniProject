
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import ReactMarkdown from "react-markdown";
import { askQuestion, errorMessage, getChat } from "../services/api.js";
import MermaidDiagram from "./MermaidDiagram.jsx";

const STARTERS = [
  "Where does the application start?",
  "Which files handle the database?",
  "How do the main modules depend on each other?",
];

function Citations({ repoId, refs }) {
  if (!refs?.length) return null;

  return (
    <div className="mt-4 border-t border-border pt-3">
      <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted">
        Source references
      </p>

      <ul className="flex flex-wrap gap-2">
        {refs.map((r) => (
          <li key={`${r.path}:${r.start_line}`}>
            <Link
              to={`/r/${repoId}/files?path=${encodeURIComponent(r.path)}&line=${r.start_line}&end=${r.end_line}`}
              className="inline-flex items-center rounded-lg border border-border bg-panel px-3 py-1.5 font-mono text-xs text-accent transition hover:bg-accent-soft"
            >
              {r.path}:{r.start_line}-{r.end_line}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function ChatBot({ repoId }) {
  const qc = useQueryClient();

  const history = useQuery({
    queryKey: ["chat", repoId],
    queryFn: () => getChat(repoId),
    staleTime: 0,
  });

  const [text, setText] = useState("");
  const [pending, setPending] = useState(null);
  const endRef = useRef(null);

  const ask = useMutation({
    mutationFn: (q) => askQuestion(repoId, q),
    onMutate: (q) => setPending(q),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["chat", repoId] }),
    onSettled: () => setPending(null),
  });

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end", behavior: "smooth" });
  }, [history.data, pending]);

  const send = (q) => {
    const question = q.trim();

    if (question.length < 3 || ask.isPending) return;

    setText("");
    ask.mutate(question);
  };

  const items = history.data ?? [];

  return (
    <div className="flex h-[calc(100vh-14rem)] min-h-[420px] flex-col overflow-hidden rounded-2xl border border-border bg-panel shadow-sm">

      <div className="flex items-center justify-between border-b border-border px-5 py-4">
        <div>
          <h2 className="text-base font-semibold">AI Codebase Assistant</h2>
          <p className="mt-1 text-xs text-muted">
            Ask questions and understand your repository
          </p>
        </div>

        <span className="rounded-full bg-accent-soft px-3 py-1 text-xs font-semibold text-accent">
          Repository aware
        </span>
      </div>

      <div
        className="min-h-0 flex-1 space-y-6 overflow-auto p-5"
        aria-live="polite"
      >
        {items.length === 0 && !pending && (
          <div className="mx-auto max-w-2xl py-6">
            <div className="mb-6 text-center">
              <div className="mx-auto mb-4 grid h-14 w-14 place-items-center rounded-2xl bg-accent-soft text-2xl text-accent">
                ✦
              </div>

              <h3 className="text-xl font-semibold">
                Understand your codebase
              </h3>

              <p className="mt-2 text-sm leading-6 text-muted">
                Ask questions about project structure, files, functions,
                dependencies, and application workflow. Answers can include
                references to the source code.
              </p>
            </div>

            <p className="mb-3 text-xs font-semibold uppercase tracking-wider text-muted">
              Try asking
            </p>

            <div className="grid gap-3 sm:grid-cols-2">
              {STARTERS.map((s) => (
                <button
                  key={s}
                  onClick={() => send(s)}
                  disabled={ask.isPending}
                  className="rounded-xl border border-border bg-panel p-4 text-left text-sm transition hover:border-accent hover:bg-accent-soft disabled:opacity-50 sm:last:col-span-2"
                >
                  <span className="mb-2 block text-accent">↗</span>
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {items.map((m, i) => (
          <div key={i} className="space-y-3">
            <div className="ml-auto max-w-[90%] rounded-2xl rounded-br-sm bg-accent px-4 py-3 text-sm leading-6 text-white">
              <p className="mb-1 text-xs font-semibold text-white/70">
                YOU
              </p>
              {m.question}
            </div>

            <div className="max-w-[95%] rounded-2xl rounded-bl-sm border border-line bg-paper p-4">
              <div className="mb-3 flex items-center gap-2">
                <span className="grid h-7 w-7 place-items-center rounded-lg bg-accent-soft text-sm text-accent">
                  AI
                </span>
                <span className="text-xs font-semibold text-muted">
                  AI ASSISTANT
                </span>
              </div>

              <div className="md prose prose-sm max-w-none break-words text-sm leading-6">
                <ReactMarkdown
                  components={{
                    code({ className, children, ...props }) {
                      const language = /language-(\w+)/.exec(className || "")?.[1];

                      if (language === "mermaid") {
                        return <MermaidDiagram chart={String(children).replace(/\n$/, "")} />;
                      }

                      return (
                        <code className={className} {...props}>
                          {children}
                        </code>
                      );
                    },
                  }}
                >
                  {m.answer}
                </ReactMarkdown>
              </div>

              <Citations repoId={repoId} refs={m.references} />
            </div>
          </div>
        ))}

        {pending && (
          <div className="space-y-3">
            <div className="ml-auto max-w-[90%] rounded-2xl bg-accent px-4 py-3 text-sm text-white">
              {pending}
            </div>

            <div className="max-w-[95%] rounded-xl border border-border bg-paper p-4">
              <p className="text-sm font-medium">AI Assistant</p>
              <p className="mt-2 text-sm text-muted">
                Searching the code and preparing an answer...
              </p>
              <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-border">
                <div className="h-full w-1/3 animate-pulse rounded-full bg-accent" />
              </div>
            </div>
          </div>
        )}

        {ask.isError && (
          <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-bad">
            {errorMessage(ask.error)}
          </p>
        )}

        <div ref={endRef} />
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          send(text);
        }}
        className="border-t border-border bg-panel p-4"
      >
        <div className="flex gap-2 rounded-xl border border-border bg-paper p-2 focus-within:border-accent">
          <input
            value={text}
            onChange={(e) => setText(e.target.value)}
            maxLength={1000}
            placeholder="Ask anything about this codebase..."
            aria-label="Your question"
            className="min-w-0 flex-1 bg-transparent px-2 text-sm outline-none"
          />

          <button
            type="submit"
            disabled={ask.isPending || text.trim().length < 3}
            className="rounded-lg bg-accent px-5 py-2 text-sm font-semibold text-white transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40"
          >
            {ask.isPending ? "Asking..." : "Ask ↗"}
          </button>
        </div>

        <p className="mt-2 text-center text-xs text-muted">
          Answers are generated using your repository context.
        </p>
      </form>
    </div>
  );
}
