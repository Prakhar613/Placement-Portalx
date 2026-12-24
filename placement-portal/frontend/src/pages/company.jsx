import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { Badge, Field, Loading, Table, Title, day, dayTime, label, useData, useToast } from "../ui";

const STAGES = ["applied", "shortlisted", "interview_scheduled", "selected", "rejected"];

/** Shows the approval state until the Placement Cell approves the company. */
function Approved({ children }) {
  const state = useData(() => api.get("/hr/company"));
  return (
    <Loading {...state}>
      {(c) => c.status === "approved" ? children : (
        <div className="card">
          <h1 className="mb-2 font-semibold">{c.name} <Badge value={c.status} /></h1>
          <p className="text-sm text-slate-600">
            {c.status === "pending"
              ? "Your registration is waiting for the Placement Cell. This page updates automatically."
              : "Your registration was rejected. Please contact the Placement Cell."}
          </p>
        </div>
      )}
    </Loading>
  );
}

function DriveList() {
  const state = useData(() => api.get("/hr/drives"));
  return (
    <>
      <Title action={<Link to="/new" className="btn">Post a drive</Link>}>Your job drives</Title>
      <Loading {...state}>
        {(rows) => (
          <Table head={["Role", "Package", "Criteria", "Deadline", "Applicants", "Status"]} count={rows.length} empty="You have not posted a drive yet.">
            {rows.map((d) => (
              <tr key={d.id}>
                <td><Link className="font-medium text-indigo-700 underline" to={`/drives/${d.id}`}>{d.title}</Link><p className="text-slate-500">{d.location}</p></td>
                <td>₹{d.package_lpa} LPA</td>
                <td>CGPA ≥ {d.min_cgpa}, backlogs ≤ {d.max_backlogs}<br /><span className="text-slate-500">{d.branches.join(", ")}</span></td>
                <td>{day(d.deadline)}</td><td>{d.applicants}</td><td><Badge value={d.status} /></td>
              </tr>
            ))}
          </Table>
        )}
      </Loading>
    </>
  );
}
export const Drives = () => <Approved><DriveList /></Approved>;

function DriveForm() {
  const navigate = useNavigate();
  const toast = useToast();
  const branches = useData(() => api.get("/branches"));

  async function submit(event) {
    event.preventDefault();
    const form = new FormData(event.target);
    const body = Object.fromEntries(form);
    body.branches = form.getAll("branches");
    body.passing_year = body.passing_year || null;
    try {
      await api.post("/hr/drives", body);
      toast("Drive posted");
      navigate("/");
    } catch (e) { toast(e.message, true); }
  }

  const input = (name, props) => <input name={name} className="input" {...props} />;
  return (
    <>
      <Title>Post a job drive</Title>
      <form onSubmit={submit} className="card grid max-w-3xl gap-3 md:grid-cols-2">
        <Field label="Job title">{input("title", { required: true, minLength: 2 })}</Field>
        <Field label="Location">{input("location")}</Field>
        <Field label="Package (LPA)">{input("package_lpa", { type: "number", step: "0.1", min: "0.1", required: true })}</Field>
        <Field label="Last date to apply">{input("deadline", { type: "date", required: true })}</Field>
        <Field label="Minimum CGPA">{input("min_cgpa", { type: "number", step: "0.01", min: 0, max: 10, defaultValue: 7, required: true })}</Field>
        <Field label="Maximum active backlogs">{input("max_backlogs", { type: "number", min: 0, defaultValue: 0, required: true })}</Field>
        <Field label="Passing year (empty = any)">{input("passing_year", { type: "number", min: 2000, max: 2100 })}</Field>
        <fieldset className="md:col-span-2">
          <legend className="mb-1 text-sm font-medium">Eligible branches</legend>
          <div className="flex flex-wrap gap-3">
            {(branches.data || []).map((b) => (
              <label key={b} className="flex items-center gap-1.5 text-sm"><input type="checkbox" name="branches" value={b} /> {b}</label>
            ))}
          </div>
        </fieldset>
        <div className="md:col-span-2"><Field label="Job description"><textarea name="description" rows={4} className="input" /></Field></div>
        <button className="btn md:col-span-2">Post drive</button>
      </form>
    </>
  );
}
export const NewDrive = () => <Approved><DriveForm /></Approved>;

export function DriveDetail() {
  const { id } = useParams();
  const toast = useToast();
  const state = useData(() => api.get(`/hr/drives/${id}`), [id]);
  const [picked, setPicked] = useState([]);
  const [when, setWhen] = useState("");
  const [venue, setVenue] = useState("");
  const [exportStatus, setExportStatus] = useState("shortlisted");

  const toggle = (appId) => setPicked((p) => (p.includes(appId) ? p.filter((x) => x !== appId) : [...p, appId]));

  async function move(status) {
    try {
      const { updated } = await api.post(`/hr/drives/${id}/status`, {
        application_ids: picked, status, interview_at: when || null, interview_venue: venue,
      });
      toast(`${updated} application(s) updated to ${label(status)}`);
      setPicked([]);
      state.reload();
    } catch (e) { toast(e.message, true); }
  }
  const run = (promise) => promise.then(state.reload, (e) => toast(e.message, true));
  const exportFile = (type) =>
    run(api.download(`/hr/drives/${id}/export?type=${type}&status=${exportStatus}`, `drive-${id}-${exportStatus}.${type}`));

  return (
    <Loading {...state}>
      {({ drive, applications, eligible }) => (
        <>
          <Title action={
            <button className="btn-light" onClick={() => run(api.patch(`/hr/drives/${id}`, { status: drive.status === "open" ? "closed" : "open" }))}>
              {drive.status === "open" ? "Close drive" : "Reopen drive"}
            </button>}>
            {drive.title} <Badge value={drive.status} />
          </Title>

          <div className="card mb-4 flex flex-wrap items-end gap-3">
            <p className="mr-auto text-sm text-slate-600">{picked.length} selected</p>
            <button className="btn-light" disabled={!picked.length} onClick={() => move("shortlisted")}>Shortlist</button>
            <input type="datetime-local" aria-label="Interview date and time" className="input !w-auto" value={when} onChange={(e) => setWhen(e.target.value)} />
            <input placeholder="Interview venue or link" className="input !w-56" value={venue} onChange={(e) => setVenue(e.target.value)} />
            <button className="btn-light" disabled={!picked.length || !when} onClick={() => move("interview_scheduled")}>Schedule interview</button>
            <button className="btn-light" disabled={!picked.length} onClick={() => move("selected")}>Select</button>
            <button className="btn-light" disabled={!picked.length} onClick={() => move("rejected")}>Reject</button>
          </div>

          <div className="mb-2 flex flex-wrap items-center gap-2">
            <h2 className="mr-auto font-semibold">Applications ({applications.length})</h2>
            <select aria-label="Which students to export" className="input !w-auto" value={exportStatus} onChange={(e) => setExportStatus(e.target.value)}>
              {["all", ...STAGES].map((s) => <option key={s} value={s}>{label(s)}</option>)}
            </select>
            <button className="btn" onClick={() => exportFile("xlsx")}>Export Excel</button>
            <button className="btn-light" onClick={() => exportFile("csv")}>Export CSV</button>
          </div>
          <Table head={["", "Student", "Branch", "CGPA", "Skills", "Resume", "Status"]} count={applications.length} empty="No applications yet.">
            {applications.map((a) => (
              <tr key={a.id}>
                <td><input type="checkbox" aria-label={`Select ${a.student.name}`} checked={picked.includes(a.id)}
                  disabled={["selected", "rejected"].includes(a.status)} onChange={() => toggle(a.id)} /></td>
                <td><p className="font-medium">{a.student.name}</p><p className="text-slate-500">{a.student.email}<br />{a.student.phone}</p></td>
                <td>{a.student.branch}</td><td>{a.student.cgpa}</td><td>{a.student.skills}</td>
                <td><button className="text-indigo-600 underline" onClick={() => run(api.download(`/resumes/${a.student.id}`, `${a.student.name}.pdf`))}>PDF</button></td>
                <td><Badge value={a.status} />{a.status === "interview_scheduled" && <p className="mt-1 text-xs text-slate-500">{dayTime(a.interview_at)}<br />{a.interview_venue}</p>}</td>
              </tr>
            ))}
          </Table>

          <h2 className="mb-2 mt-6 font-semibold">All eligible students ({eligible.length}), filtered automatically</h2>
          <Table head={["Student", "Branch", "CGPA", "Backlogs", "Applied"]} count={eligible.length} empty="No student matches the criteria right now.">
            {eligible.map((s) => (
              <tr key={s.id}><td>{s.name}</td><td>{s.branch}</td><td>{s.cgpa}</td><td>{s.backlogs}</td><td>{s.applied ? "Yes" : "Not yet"}</td></tr>
            ))}
          </Table>
        </>
      )}
    </Loading>
  );
}
