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
    <ul className="mt-3 flex flex-wrap gap-2">
      {refs.map((r) => (
        <li key={`${r.path}:${r.start_line}`}>
          <Link
            to={`/r/${repoId}/files?path=${encodeURIComponent(r.path)}&line=${r.start_line}&end=${r.end_line}`}
            className="inline-block rounded border border-line bg-paper px-2 py-0.5 font-mono text-xs hover:bg-accent-soft"
          >
            {r.path}:{r.start_line}-{r.end_line}
          </Link>
        </li>
      ))}
    </ul>
  );
}

export default function ChatBot({ repoId }) {
  const qc = useQueryClient();
  const history = useQuery({ queryKey: ["chat", repoId], queryFn: () => getChat(repoId), staleTime: 0 });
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
  endRef.current?.scrollIntoView({ block: "end" });
}, [history.data, pending]);

  const send = (q) => {
    const question = q.trim();
    if (question.length < 3 || ask.isPending) return;
    setText("");
    ask.mutate(question);
  };

  const items = history.data ?? [];

  return (
    <div className="flex h-[calc(100vh-14rem)] min-h-[360px] flex-col rounded border border-line bg-surface">
      <div className="min-h-0 flex-1 space-y-6 overflow-auto p-5" aria-live="polite">
        {items.length === 0 && !pending && (
          <div>
            <p className="mb-3 text-muted">Ask about how this project works. Answers cite the exact lines they come from.</p>
            <div className="flex flex-wrap gap-2">
              {STARTERS.map((s) => (
                <button key={s} onClick={() => send(s)} className="rounded border border-line px-3 py-1.5 text-sm hover:bg-accent-soft">
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}
        {items.map((m, i) => (
          <div key={i} className="space-y-3">
            <p className="font-medium">{m.question}</p>
            <div className="md">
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
        ))}
        {pending && (
          <div className="space-y-2">
            <p className="font-medium">{pending}</p>
            <p className="text-muted">Searching the code…</p>
          </div>
        )}
        {ask.isError && <p role="alert" className="text-bad">{errorMessage(ask.error)}</p>}
        <div ref={endRef} />
      </div>
      <form
        onSubmit={(e) => { e.preventDefault(); send(text); }}
        className="flex gap-2 border-t border-line p-3"
      >
        <input
          value={text}
          onChange={(e) => setText(e.target.value)}
          maxLength={1000}
          placeholder="Ask a question about this codebase"
          aria-label="Your question"
          className="min-w-0 flex-1 rounded border border-line bg-paper px-3 py-2"
        />
        <button type="submit" disabled={ask.isPending || text.trim().length < 3} className="rounded bg-accent px-4 py-2 font-medium text-white disabled:opacity-50">
          Ask
        </button>
      </form>
    </div>
  );
}
