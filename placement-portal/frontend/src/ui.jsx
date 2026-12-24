import { createContext, useCallback, useContext, useEffect, useState } from "react";

export const LiveContext = createContext(0); // increases on every live update
export const ToastContext = createContext(() => {});
export const useToast = () => useContext(ToastContext);

/** Load data, and reload it automatically when the server pushes an update. */
export function useData(loader, deps = []) {
  const live = useContext(LiveContext);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const reload = useCallback(() => loader().then(setData, (e) => setError(e.message)), deps);
  useEffect(() => { setError(""); reload(); }, [reload, live]);
  return { data, error, reload };
}

export function Loading({ data, error, children }) {
  if (error) return <p className="card text-red-700">{error}</p>;
  if (data === null) return <p className="text-sm text-slate-500">Loading…</p>;
  return children(data);
}

const COLORS = {
  applied: "bg-slate-100 text-slate-700", shortlisted: "bg-sky-100 text-sky-800",
  interview_scheduled: "bg-amber-100 text-amber-800", selected: "bg-emerald-100 text-emerald-800",
  rejected: "bg-red-100 text-red-700", approved: "bg-emerald-100 text-emerald-800",
  pending: "bg-amber-100 text-amber-800", open: "bg-emerald-100 text-emerald-800",
  closed: "bg-slate-100 text-slate-700",
};
export const label = (s) => s.split("_").map((w) => w[0].toUpperCase() + w.slice(1)).join(" ");
export const Badge = ({ value }) => (
  <span className={`inline-block whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-medium ${COLORS[value] || ""}`}>
    {label(value)}
  </span>
);

export const day = (v) => new Date(v).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
export const dayTime = (v) => new Date(v).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });

export const Title = ({ children, action }) => (
  <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
    <h1 className="text-xl font-semibold">{children}</h1>
    {action}
  </div>
);
export const Field = ({ label: text, children }) => (
  <label className="block text-sm font-medium text-slate-700">
    <span className="mb-1 block">{text}</span>
    {children}
  </label>
);
export const Table = ({ head, empty, children, count }) => (
  <div className="card overflow-x-auto !p-2">
    <table className="table">
      <thead><tr>{head.map((h, i) => <th key={i}>{h}</th>)}</tr></thead>
      <tbody>{children}</tbody>
    </table>
    {count === 0 && <p className="p-4 text-sm text-slate-500">{empty}</p>}
  </div>
);
