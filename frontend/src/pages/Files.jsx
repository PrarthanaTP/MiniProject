
import { useParams, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import CodeViewer from "../components/CodeViewer.jsx";
import FileExplorer from "../components/FileExplorer.jsx";
import QueryState from "../components/QueryState.jsx";
import { errorMessage, getFile, getFiles } from "../services/api.js";

export default function Files() {
  const { id } = useParams();
  const [sp, setSp] = useSearchParams();
  const path = sp.get("path");
  const line = Number(sp.get("line")) || null;
  const end = Number(sp.get("end")) || line;

  const files = useQuery({
    queryKey: ["files", id],
    queryFn: () => getFiles(id),
  });

  const file = useQuery({
    queryKey: ["file", id, path],
    queryFn: () => getFile(id, path),
    enabled: Boolean(path),
  });

  const open = (p, l, e) => {
    const next = { path: p };
    if (l) next.line = String(l);
    if (e) next.end = String(e);
    setSp(next);
  };

  return (
    <QueryState q={files}>
      {(list) => (
        <section className="flex h-[calc(100vh-9.5rem)] min-h-[480px] flex-col overflow-hidden rounded-2xl border border-line bg-surface shadow-sm">
          <header className="flex shrink-0 items-center justify-between border-b border-line px-5 py-4">
            <div>
              <h1 className="text-lg font-semibold text-ink">
                Repository files
              </h1>
              <p className="mt-1 text-xs text-muted">
                Browse folders and explore source code.
              </p>
            </div>
            
          </header>

          <div className="grid min-h-0 flex-1 lg:grid-cols-[18rem_minmax(0,1fr)]">
            <aside className="min-h-0 border-b border-line bg-paper lg:border-b-0 lg:border-r">
              <div className="flex h-full max-h-56 flex-col lg:max-h-none">
                <div className="border-b border-line px-4 py-3">
                  <p className="text-xs font-semibold uppercase tracking-wider text-muted">
                    Project structure
                  </p>
                </div>
                <div className="min-h-0 flex-1 overflow-auto">
                  <FileExplorer
                    files={list}
                    selected={path}
                    onSelect={(p) => open(p)}
                  />
                </div>
              </div>
            </aside>

            <main className="min-h-0 min-w-0 overflow-hidden bg-surface">
              {!path && (
                <div className="flex h-full min-h-[220px] flex-col items-center justify-center px-6 py-12 text-center">
                  <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-accent-soft text-3xl text-accent">
                    {"</>"}
                  </div>
                  <h2 className="text-lg font-semibold text-ink">
                    Select a file to explore
                  </h2>
                  <p className="mt-2 max-w-sm text-sm leading-6 text-muted">
                    Choose a file from the project structure to read its source
                    code, functions, and imports.
                  </p>
                </div>
              )}

              {path && file.isLoading && (
                <div className="p-6 text-sm text-muted">
                  Loading file contents…
                </div>
              )}

              {path && file.isError && (
                <div
                  role="alert"
                  className="m-5 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-bad"
                >
                  {errorMessage(file.error)}
                </div>
              )}

              {file.data && path && (
                <CodeViewer
                  file={file.data}
                  start={line}
                  end={end}
                  onOpen={(p) => open(p)}
                  onJump={(l, e) => open(path, l, e)}
                />
              )}
            </main>
          </div>
        </section>
      )}
    </QueryState>
  );
}
