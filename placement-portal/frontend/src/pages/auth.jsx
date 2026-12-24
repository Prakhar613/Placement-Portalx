import { useState } from "react";
import { api } from "../api";
import { Field, useToast } from "../ui";

const MODES = { login: "Log in", student: "Student sign-up", company: "Company sign-up" };

export default function Auth({ onDone }) {
  const [mode, setMode] = useState("login");
  const [busy, setBusy] = useState(false);
  const toast = useToast();

  async function submit(event) {
    event.preventDefault();
    const body = Object.fromEntries(new FormData(event.target));
    setBusy(true);
    try {
      onDone(await api.post(mode === "login" ? "/login" : `/register/${mode}`, body));
    } catch (e) {
      toast(e.message, true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-md px-4 py-12">
      <h1 className="mb-1 text-center text-2xl font-bold text-indigo-700">Campus Placement Portal</h1>
      <p className="mb-6 text-center text-sm text-slate-500">For the Placement Cell, recruiters and students</p>
      <div className="mb-3 grid grid-cols-3 gap-1 rounded-lg bg-slate-200 p-1">
        {Object.entries(MODES).map(([key, text]) => (
          <button key={key} onClick={() => setMode(key)}
            className={`rounded-md px-2 py-1.5 text-xs font-medium ${mode === key ? "bg-white shadow" : "text-slate-600"}`}>
            {text}
          </button>
        ))}
      </div>
      <form key={mode} onSubmit={submit} className="card space-y-3">
        {mode === "student" && <Field label="Full name"><input name="name" className="input" required minLength={2} /></Field>}
        {mode === "company" && (
          <>
            <Field label="Company name"><input name="name" className="input" required minLength={2} /></Field>
            <Field label="Contact person"><input name="contact_person" className="input" required minLength={2} /></Field>
            <Field label="Website"><input name="website" className="input" /></Field>
            <Field label="About the company"><textarea name="description" className="input" rows={2} /></Field>
          </>
        )}
        <Field label="Email"><input name="email" type="email" className="input" required /></Field>
        <Field label="Password">
          <input name="password" type="password" className="input" required minLength={mode === "login" ? 1 : 8} />
        </Field>
        <button className="btn w-full" disabled={busy}>{mode === "login" ? "Log in" : "Create account"}</button>
        {mode === "company" && <p className="text-xs text-slate-500">The Placement Cell must approve your company before you can post drives.</p>}
      </form>
    </div>
  );
}
