import { useEffect, useState } from "react";
import { ArrowRight, LockKeyhole, LogOut, ShieldCheck } from "lucide-react";
import Cms from "./Cms";
import "./admin.css";

type Session = { csrf: string; authorized: boolean; name: string };

export default function AdminPortal() {
  const [session, setSession] = useState<Session>();
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function refresh() {
    try {
      const response = await fetch("/api/admin/session/", { credentials: "same-origin", cache: "no-store" });
      if (!response.ok) throw Error("Session unavailable. Try again.");
      const data: Session = await response.json();
      setSession(data);
      if (data.authorized && location.hash !== "#/CMS") location.replace("/medlife_admin/#/CMS");
      if (!data.authorized && location.hash) location.replace("/medlife_admin/");
    } catch (cause) { setError((cause as Error).message); }
    finally { setLoading(false); }
  }
  useEffect(() => {
    refresh();
    const check = () => { if (document.visibilityState === "visible") refresh(); };
    window.addEventListener("focus", check);
    return () => window.removeEventListener("focus", check);
  }, []);

  async function signIn(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || !session) return;
    setBusy(true); setError("");
    const data = Object.fromEntries(new FormData(event.currentTarget));
    try {
      const response = await fetch("/api/admin/login/", {
        method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": session.csrf },
        body: JSON.stringify(data),
      });
      const body = await response.json();
      if (!response.ok) throw Error(body.detail || "Sign-in failed.");
      await refresh();
      setBusy(false);
      location.assign("/medlife_admin/#/CMS");
    } catch (cause) { setError((cause as Error).message); setBusy(false); }
  }

  async function signOut() {
    if (!session || busy) return;
    setBusy(true); setError("");
    try {
      const response = await fetch("/api/admin/logout/", {
        method: "POST", credentials: "same-origin", headers: { "X-CSRFToken": session.csrf },
      });
      if (!response.ok) throw Error("Could not sign out. Try again.");
      location.replace("/medlife_admin/");
    } catch (cause) { setError((cause as Error).message); setBusy(false); }
  }

  if (loading) return <main className="adminLoading" role="status">Checking your admin session…</main>;
  if (session?.authorized) return <div className="adminPortal">
    <header className="adminBar"><a href="/" className="adminBrand">✚ MedLife</a><span>Content management</span><div><span>{session.name}</span><button onClick={signOut} disabled={busy}><LogOut size={17} /> Sign out</button></div></header>
    {error && <p className="warning wrap" role="alert">{error}</p>}
    <Cms csrf={session.csrf} />
  </div>;
  return <main className="adminLogin">
    <div className="adminLoginCard">
      <a className="adminBrand" href="/">✚ MedLife</a>
      <div className="adminIcon"><ShieldCheck size={27} /></div>
      <p className="eyebrow">Authorized staff</p>
      <h1>Admin sign in</h1>
      <p>Manage MedLife website content through your secure staff account.</p>
      {error && <p className="warning" role="alert">{error}</p>}
      <form onSubmit={signIn}>
        <label>Email address<input name="email" type="email" autoComplete="username" required autoFocus /></label>
        <label>Password<input name="password" type="password" autoComplete="current-password" required /></label>
        <button className="btn" disabled={busy || !session}><LockKeyhole size={17} /> {busy ? "Signing in…" : "Sign in"} <ArrowRight size={17} /></button>
      </form>
      <small>Admin access is monitored. Use your assigned account only.</small>
    </div>
  </main>;
}
