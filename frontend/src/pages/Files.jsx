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

  const files = useQuery({ queryKey: ["files", id], queryFn: () => getFiles(id) });
  const file = useQuery({ queryKey: ["file", id, path], queryFn: () => getFile(id, path), enabled: Boolean(path) });

  const open = (p, l, e) => {
    const next = { path: p };
    if (l) next.line = String(l);
    if (e) next.end = String(e);
    setSp(next);
  };

  return (
    <QueryState q={files}>
      {(list) => (
        <div className="grid h-[calc(100vh-9.5rem)] min-h-[420px] overflow-hidden rounded border border-line bg-surface lg:grid-cols-[18rem_1fr]">
          <div className="max-h-56 min-h-0 border-b border-line lg:max-h-none lg:border-b-0 lg:border-r">
            <FileExplorer files={list} selected={path} onSelect={(p) => open(p)} />
          </div>
          <div className="min-h-0 min-w-0">
            {!path && <p className="p-6 text-muted">Choose a file to read it here, with its functions and imports beside it.</p>}
            {path && file.isLoading && <p className="p-6 text-muted">Loading…</p>}
            {path && file.isError && <p role="alert" className="p-6 text-bad">{errorMessage(file.error)}</p>}
            {file.data && path && (
              <CodeViewer
                file={file.data}
                start={line}
                end={end}
                onOpen={(p) => open(p)}
                onJump={(l, e) => open(path, l, e)}
              />
            )}
          </div>
        </div>
      )}
    </QueryState>
  );
}
