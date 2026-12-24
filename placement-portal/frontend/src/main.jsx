import { StrictMode, useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, NavLink, Navigate, Route, Routes } from "react-router-dom";
import { io } from "socket.io-client";
import { api, getToken } from "./api";
import "./index.css";
import * as Admin from "./pages/admin";
import Auth from "./pages/auth";
import * as Company from "./pages/company";
import * as Student from "./pages/student";
import { LiveContext, ToastContext } from "./ui";

const MENUS = {
  admin: [["/", "Analytics", Admin.Analytics], ["/companies", "Companies", Admin.Companies],
          ["/students", "Students", Admin.Students], ["/drives", "Drives", Admin.Drives],
          ["/policy", "Eligibility Policy", Admin.PolicyPage]],
  hr: [["/", "Job Drives", Company.Drives], ["/new", "Post a Drive", Company.NewDrive]],
  student: [["/", "Eligible Drives", Student.Drives], ["/applications", "My Applications", Student.Applications],
            ["/profile", "My Profile", Student.Profile]],
};

function App() {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(!getToken());
  const [live, setLive] = useState(0);
  const [toasts, setToasts] = useState([]);

  const toast = useCallback((message, bad = false) => {
    const id = Math.random();
    setToasts((all) => [...all, { id, message, bad }]);
    setTimeout(() => setToasts((all) => all.filter((t) => t.id !== id)), 4500);
  }, []);

  useEffect(() => {
    if (getToken()) api.get("/me").then(setUser).catch(() => {}).finally(() => setReady(true));
  }, []);

  useEffect(() => {
    if (!user) return;
    const socket = io({ auth: { token: getToken() } });
    socket.on("update", ({ message }) => { toast(message); setLive((n) => n + 1); });
    return () => socket.close();
  }, [user, toast]);

  const signIn = ({ token, user }) => { localStorage.setItem("token", token); setUser(user); };
  const signOut = () => { localStorage.removeItem("token"); window.location.assign("/login"); };

  if (!ready) return null;
  return (
    <ToastContext.Provider value={toast}>
      <LiveContext.Provider value={live}>
        {!user ? (
          <Auth onDone={signIn} />
        ) : (
          <>
            <header className="border-b border-slate-200 bg-white">
              <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
                <span className="font-bold text-indigo-700">Campus Placement Portal</span>
                <nav className="order-last flex w-full flex-wrap gap-1 md:order-none md:w-auto md:flex-1">
                  {MENUS[user.role].map(([path, text]) => (
                    <NavLink key={path} to={path} end className={({ isActive }) =>
                      `rounded-lg px-3 py-1.5 text-sm ${isActive ? "bg-indigo-50 font-medium text-indigo-700" : "text-slate-600 hover:bg-slate-100"}`}>
                      {text}
                    </NavLink>
                  ))}
                </nav>
                <span className="ml-auto text-sm text-slate-500">{user.name}</span>
                <button className="btn-light" onClick={signOut}>Log out</button>
              </div>
            </header>
            <main className="mx-auto max-w-6xl px-4 py-6">
              <Routes>
                {MENUS[user.role].map(([path, , Page]) => <Route key={path} path={path} element={<Page />} />)}
                {user.role === "hr" && <Route path="/drives/:id" element={<Company.DriveDetail />} />}
                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </main>
          </>
        )}
        <div className="fixed bottom-4 right-4 z-10 space-y-2" aria-live="polite">
          {toasts.map((t) => (
            <div key={t.id} className={`rounded-lg px-4 py-3 text-sm text-white shadow-lg ${t.bad ? "bg-red-600" : "bg-slate-900"}`}>
              {t.message}
            </div>
          ))}
        </div>
      </LiveContext.Provider>
    </ToastContext.Provider>
  );
}

createRoot(document.getElementById("root")).render(
  <StrictMode><BrowserRouter><App /></BrowserRouter></StrictMode>
);
