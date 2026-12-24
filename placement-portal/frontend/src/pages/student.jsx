import { Link } from "react-router-dom";
import { api } from "../api";
import { Badge, Field, Loading, Title, day, dayTime, label, useData, useToast } from "../ui";

export function Drives() {
  const toast = useToast();
  const state = useData(() => api.get("/student/drives"));
  async function apply(drive) {
    try {
      await api.post(`/student/drives/${drive.id}/apply`);
      toast(`Applied to ${drive.company}`);
      state.reload();
    } catch (e) { toast(e.message, true); }
  }
  return (
    <>
      <Title>Drives you are eligible for</Title>
      <Loading {...state}>
        {({ drives, hidden_reasons }) => (
          <>
            {drives.length === 0 && <p className="card text-sm text-slate-600">No new eligible drives right now.</p>}
            <div className="grid gap-3 md:grid-cols-2">
              {drives.map((d) => (
                <article key={d.id} className="card flex flex-col">
                  <h2 className="font-semibold">{d.title}</h2>
                  <p className="text-sm text-slate-500">{d.company} · {d.location || "Location not given"}</p>
                  <p className="my-2 text-lg font-semibold text-indigo-700">₹{d.package_lpa} LPA</p>
                  <p className="mb-3 flex-1 text-sm text-slate-600">{d.description}</p>
                  <div className="flex items-center justify-between">
                    <span className="text-xs text-slate-500">Apply by {day(d.deadline)}</span>
                    <button className="btn" onClick={() => apply(d)}>One-Click Apply</button>
                  </div>
                </article>
              ))}
            </div>
            {Object.keys(hidden_reasons).length > 0 && (
              <div className="mt-5 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
                <p className="font-medium">Why some drives are hidden</p>
                <ul className="list-disc pl-5">
                  {Object.entries(hidden_reasons).map(([reason, n]) => <li key={reason}>{reason} ({n} drive{n > 1 ? "s" : ""})</li>)}
                </ul>
                <Link to="/profile" className="underline">Check your profile</Link>
              </div>
            )}
          </>
        )}
      </Loading>
    </>
  );
}

const STEPS = ["applied", "shortlisted", "interview_scheduled", "selected"];

function Tracker({ history }) {
  const reached = Object.fromEntries(history.map((h) => [h.status, h.at]));
  const steps = reached.rejected ? [...STEPS.filter((s) => reached[s]), "rejected"] : STEPS;
  return (
    <ol className="mt-3 flex flex-wrap gap-2">
      {steps.map((s) => (
        <li key={s} className={`min-w-32 flex-1 border-t-4 pt-1 text-xs ${!reached[s] ? "border-slate-200 text-slate-400" : s === "rejected" ? "border-red-500" : "border-indigo-600"}`}>
          <p className="font-medium">{label(s)}</p>
          {reached[s] && <p className="text-slate-500">{day(reached[s])}</p>}
        </li>
      ))}
    </ol>
  );
}

export function Applications() {
  const state = useData(() => api.get("/student/applications"));
  return (
    <>
      <Title>My applications</Title>
      <Loading {...state}>
        {(rows) => rows.length === 0 ? <p className="card text-sm text-slate-600">You have not applied to any drive yet.</p> : (
          <div className="space-y-3">
            {rows.map((a) => (
              <article key={a.id} className="card">
                <div className="flex justify-between gap-2">
                  <div>
                    <h2 className="font-semibold">{a.drive.title}</h2>
                    <p className="text-sm text-slate-500">{a.drive.company} · ₹{a.drive.package_lpa} LPA</p>
                  </div>
                  <div><Badge value={a.status} /></div>
                </div>
                {a.status === "interview_scheduled" && (
                  <p className="mt-3 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">
                    Interview: <strong>{dayTime(a.interview_at)}</strong>{a.interview_venue && ` at ${a.interview_venue}`}
                  </p>
                )}
                <Tracker history={a.history} />
              </article>
            ))}
          </div>
        )}
      </Loading>
    </>
  );
}

export function Profile() {
  const toast = useToast();
  const state = useData(async () => {
    const [profile, branches] = await Promise.all([api.get("/student/profile"), api.get("/branches")]);
    return { profile, branches };
  });

  async function save(event) {
    event.preventDefault();
    const body = Object.fromEntries(new FormData(event.target));
    try {
      await api.put("/student/profile", body);
      toast("Profile saved");
      state.reload();
    } catch (e) { toast(e.message, true); }
  }
  async function upload(event) {
    const file = event.target.files[0];
    if (!file) return;
    const body = new FormData();
    body.append("file", file);
    try {
      await api.post("/student/resume", body);
      toast("Resume uploaded");
      state.reload();
    } catch (e) { toast(e.message, true); }
    event.target.value = "";
  }

  return (
    <Loading {...state}>
      {({ profile: p, branches }) => {
        const input = (name, props) => <input name={name} defaultValue={p[name] ?? ""} className="input" {...props} />;
        return (
          <>
            <Title>My profile</Title>
            <p className={`mb-3 rounded-lg p-3 text-sm ${p.verified ? "bg-emerald-50 text-emerald-800" : "bg-amber-50 text-amber-900"}`}>
              {p.verified ? "Your academic details are verified by the TPO." : "Waiting for TPO verification. Changing academic details needs a new verification."}
            </p>
            <form key={JSON.stringify(p)} onSubmit={save} className="card grid max-w-3xl gap-3 md:grid-cols-2">
              <Field label="Full name">{input("name", { required: true })}</Field>
              <Field label="Roll number">{input("roll_no", { required: true })}</Field>
              <Field label="Phone">{input("phone")}</Field>
              <Field label="Branch">
                <select name="branch" defaultValue={p.branch || ""} className="input" required>
                  <option value="" disabled>Choose…</option>
                  {branches.map((b) => <option key={b}>{b}</option>)}
                </select>
              </Field>
              <Field label="CGPA">{input("cgpa", { type: "number", step: "0.01", min: 0, max: 10, required: true })}</Field>
              <Field label="Active backlogs">{input("backlogs", { type: "number", min: 0, required: true })}</Field>
              <Field label="Passing year">{input("passing_year", { type: "number", min: 2000, max: 2100, required: true })}</Field>
              <Field label="Skills">{input("skills")}</Field>
              <button className="btn md:col-span-2">Save profile</button>
            </form>
            <div className="card mt-4 max-w-3xl">
              <h2 className="mb-2 font-semibold">Resume (PDF, up to 2 MB)</h2>
              <input type="file" accept="application/pdf" aria-label="Upload resume" onChange={upload} className="text-sm" />
              {p.has_resume && (
                <button className="btn-light mt-2 block" onClick={() => api.download(`/resumes/${p.id}`, "resume.pdf").catch((e) => toast(e.message, true))}>
                  Download current resume
                </button>
              )}
            </div>
          </>
        );
      }}
    </Loading>
  );
}
