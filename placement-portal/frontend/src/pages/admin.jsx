import { api } from "../api";
import { Badge, Field, Loading, Table, Title, day, label, useData, useToast } from "../ui";

const Stat = ({ name, value }) => (
  <div className="card">
    <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{name}</p>
    <p className="mt-1 text-2xl font-semibold">{value}</p>
  </div>
);

const Bars = ({ title, rows }) => (
  <div className="card">
    <h2 className="mb-3 font-semibold">{title}</h2>
    {rows.length === 0 && <p className="text-sm text-slate-500">No data yet.</p>}
    {rows.map(([name, value, max, text]) => (
      <div key={name} className="mb-3">
        <div className="mb-1 flex justify-between text-sm"><span>{name}</span><span className="text-slate-500">{text}</span></div>
        <div className="h-2 rounded bg-slate-100">
          <div className="h-2 rounded bg-indigo-500" style={{ width: `${max ? (value * 100) / max : 0}%` }} />
        </div>
      </div>
    ))}
  </div>
);

export function Analytics() {
  const state = useData(() => api.get("/admin/analytics"));
  return (
    <>
      <Title>Placement analytics</Title>
      <Loading {...state}>
        {(a) => (
          <>
            <div className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-4">
              <Stat name="Students placed" value={`${a.placed} / ${a.total_students}`} />
              <Stat name="Placement rate" value={`${a.placement_rate}%`} />
              <Stat name="Highest package" value={`₹${a.highest_package} LPA`} />
              <Stat name="Average package" value={`₹${a.average_package} LPA`} />
              <Stat name="Verified students" value={a.verified_students} />
              <Stat name="Companies awaiting approval" value={a.pending_companies} />
            </div>
            <div className="grid gap-3 md:grid-cols-3">
              <Bars title="Placed by branch" rows={a.branches.map((b) => [b.branch, b.placed, b.total, `${b.placed} of ${b.total}`])} />
              <Bars title="Selections by company" rows={a.companies.map((c) => [c.company, c.selected, a.companies[0].selected, c.selected])} />
              <Bars title="Applications by stage" rows={Object.entries(a.statuses).map(([s, n]) => [label(s), n, Math.max(...Object.values(a.statuses)), n])} />
            </div>
          </>
        )}
      </Loading>
    </>
  );
}

function useAction(reload) {
  const toast = useToast();
  return async (promise, message) => {
    try { await promise; toast(message); } catch (e) { toast(e.message, true); }
    reload();
  };
}

export function Companies() {
  const state = useData(() => api.get("/admin/companies"));
  const act = useAction(state.reload);
  const decide = (c, status) => act(api.patch(`/admin/companies/${c.id}`, { status }), `${c.name} ${status}`);
  return (
    <>
      <Title>Company registrations</Title>
      <Loading {...state}>
        {(rows) => (
          <Table head={["Company", "Contact", "Status", ""]} count={rows.length} empty="No companies yet.">
            {rows.map((c) => (
              <tr key={c.id}>
                <td><p className="font-medium">{c.name}</p><p className="text-slate-500">{c.website || c.description}</p></td>
                <td>{c.contact_person}<br /><span className="text-slate-500">{c.email}</span></td>
                <td><Badge value={c.status} /></td>
                <td className="space-x-2 text-right">
                  {c.status !== "approved" && <button className="btn-light" onClick={() => decide(c, "approved")}>Approve</button>}
                  {c.status !== "rejected" && <button className="btn-light" onClick={() => decide(c, "rejected")}>Reject</button>}
                </td>
              </tr>
            ))}
          </Table>
        )}
      </Loading>
    </>
  );
}

export function Students() {
  const state = useData(() => api.get("/admin/students"));
  const act = useAction(state.reload);
  const verify = (s) => act(
    api.patch(`/admin/students/${s.id}`, { verified: !s.verified, cgpa: s.cgpa, backlogs: s.backlogs }),
    `${s.name} ${s.verified ? "unverified" : "verified"}`);
  return (
    <>
      <Title>Students</Title>
      <Loading {...state}>
        {(rows) => (
          <Table head={["Student", "Branch", "CGPA", "Backlogs", "Batch", "Placed", "Resume", "Verification"]}
            count={rows.length} empty="No students yet.">
            {rows.map((s) => (
              <tr key={s.id}>
                <td><p className="font-medium">{s.name}</p><p className="text-slate-500">{s.roll_no || s.email}</p></td>
                <td>{s.branch || "-"}</td><td>{s.cgpa ?? "-"}</td><td>{s.backlogs ?? "-"}</td><td>{s.passing_year || "-"}</td>
                <td>{s.placed ? "Yes" : "No"}</td>
                <td>{s.has_resume
                  ? <button className="text-indigo-600 underline" onClick={() => act(api.download(`/resumes/${s.id}`, `${s.name}.pdf`), "Resume downloaded")}>PDF</button>
                  : "-"}</td>
                <td>
                  <button className={s.verified ? "btn-light" : "btn !px-3 !py-1.5"} disabled={s.cgpa === null} onClick={() => verify(s)}>
                    {s.verified ? "Verified ✓ (undo)" : "Verify"}
                  </button>
                </td>
              </tr>
            ))}
          </Table>
        )}
      </Loading>
    </>
  );
}

export function Drives() {
  const state = useData(() => api.get("/admin/drives"));
  return (
    <>
      <Title>All job drives</Title>
      <Loading {...state}>
        {(rows) => (
          <Table head={["Drive", "Package", "Criteria", "Deadline", "Applicants", "Status"]} count={rows.length} empty="No drives yet.">
            {rows.map((d) => (
              <tr key={d.id}>
                <td><p className="font-medium">{d.title}</p><p className="text-slate-500">{d.company}</p></td>
                <td>₹{d.package_lpa} LPA</td>
                <td>CGPA ≥ {d.min_cgpa}<br /><span className="text-slate-500">{d.branches.join(", ")}</span></td>
                <td>{day(d.deadline)}</td><td>{d.applicants}</td><td><Badge value={d.status} /></td>
              </tr>
            ))}
          </Table>
        )}
      </Loading>
    </>
  );
}

export function PolicyPage() {
  const state = useData(() => api.get("/admin/policy"));
  const toast = useToast();
  async function save(event) {
    event.preventDefault();
    const form = new FormData(event.target);
    try {
      await api.put("/admin/policy", {
        min_cgpa: Number(form.get("min_cgpa")), max_backlogs: Number(form.get("max_backlogs")),
        allow_placed: form.get("allow_placed") === "on",
      });
      toast("Policy saved");
      state.reload();
    } catch (e) { toast(e.message, true); }
  }
  return (
    <>
      <Title>College eligibility policy</Title>
      <Loading {...state}>
        {(p) => (
          <form onSubmit={save} className="card max-w-md space-y-3">
            <p className="text-sm text-slate-500">These rules apply to every drive, on top of the company's own criteria. The stricter value wins.</p>
            <Field label="Minimum CGPA"><input name="min_cgpa" type="number" step="0.01" min="0" max="10" defaultValue={p.min_cgpa} className="input" required /></Field>
            <Field label="Maximum active backlogs"><input name="max_backlogs" type="number" min="0" max="50" defaultValue={p.max_backlogs} className="input" required /></Field>
            <label className="flex items-center gap-2 text-sm">
              <input name="allow_placed" type="checkbox" defaultChecked={p.allow_placed} /> Placed students may apply to more drives
            </label>
            <button className="btn">Save policy</button>
          </form>
        )}
      </Loading>
    </>
  );
}
