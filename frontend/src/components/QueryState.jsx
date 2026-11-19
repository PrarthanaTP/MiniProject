import { errorMessage } from "../services/api.js";

/** Renders loading and error states for a react-query result, then calls children(data). */
export default function QueryState({ q, children, empty }) {
  if (q.isLoading) return <p className="text-muted">Loading…</p>;
  if (q.isError)
    return (
      <p role="alert" className="text-bad">
        {errorMessage(q.error)}
      </p>
    );
  if (empty && empty(q.data)) return <p className="text-muted">{empty(q.data)}</p>;
  return children(q.data);
}
