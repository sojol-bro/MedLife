import { useEffect, useState } from "react";
import { RefreshCw, RotateCcw } from "lucide-react";
import "./directory-cms.css";

type Department = { id: number; name: string };
type Doctor = {
  id: number; full_name: string; doctor_code: string; registration_number: string;
  department_id: number; department_name: string; qualification: string | null;
  specialization: string | null; biography: string | null; phone: string | null;
  email: string | null; consultation_fee: number; assignment_active: boolean; shared: boolean;
};
type Staff = {
  id: number; staff_code: string; full_name: string; role: string;
  department_id: number | null; email: string; phone: string | null; is_active: boolean;
};
type Kind = "doctors" | "staff";
type Form = Record<string, string>;

const roles = [
  ["reception", "Reception"], ["lab_technician", "Lab technician"],
  ["report_reviewer", "Report reviewer"], ["finance_officer", "Finance officer"],
  ["branch_manager", "Branch manager"],
];
const emptyDoctor: Form = { full_name: "", doctor_code: "", registration_number: "", department_id: "", qualification: "", specialization: "", biography: "", phone: "", email: "", consultation_fee: "" };
const emptyStaff: Form = { full_name: "", role: "reception", department_id: "", email: "", phone: "" };

function message(body: unknown): string {
  if (!body || typeof body !== "object") return "The request failed. Try again.";
  const details = body as Record<string, unknown>;
  if (typeof details.detail === "string") return details.detail;
  return Object.entries(details).map(([key, value]) => `${key}: ${Array.isArray(value) ? value.join(", ") : String(value)}`).join(" ") || "The request failed. Try again.";
}

export default function DirectoryCms({ csrf, branchName }: { csrf: string; branchName: string }) {
  const [kind, setKind] = useState<Kind>("doctors");
  const [query, setQuery] = useState("");
  const [doctors, setDoctors] = useState<Doctor[]>([]);
  const [staff, setStaff] = useState<Staff[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [selected, setSelected] = useState<Doctor | Staff | null>(null);
  const [draft, setDraft] = useState<Form>(emptyDoctor);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  async function request<T>(path: string, method = "GET", body?: object): Promise<T> {
    const response = await fetch("/api/cms/" + path, {
      method, credentials: "same-origin", cache: "no-store",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
      body: body ? JSON.stringify(body) : undefined,
    });
    const data = await response.json().catch(() => null);
    if (!response.ok) throw Error(message(data));
    return data as T;
  }

  async function load(activeKind = kind, activeQuery = query) {
    setLoading(true);
    try {
      const [list, choices] = await Promise.all([
        request<{ results: Doctor[] | Staff[] }>(`${activeKind}/?q=${encodeURIComponent(activeQuery)}`),
        request<Department[]>("departments/"),
      ]);
      if (activeKind === "doctors") setDoctors(list.results as Doctor[]);
      else setStaff(list.results as Staff[]);
      setDepartments(choices);
      setError("");
    } catch (cause) { setError((cause as Error).message); }
    finally { setLoading(false); }
  }
  useEffect(() => {
    const timer = window.setTimeout(() => { load(kind, query); }, 250);
    return () => window.clearTimeout(timer);
  }, [kind, query]);

  function choose(row: Doctor | Staff | null) {
    setSelected(row);
    setError(""); setSuccess("");
    if (kind === "doctors") {
      const doctor = row as Doctor | null;
      setDraft(doctor ? Object.fromEntries(Object.keys(emptyDoctor).map(key => [key, String(doctor[key as keyof Doctor] ?? "")])) : { ...emptyDoctor });
    } else {
      const member = row as Staff | null;
      setDraft(member ? Object.fromEntries(Object.keys(emptyStaff).map(key => [key, String(member[key as keyof Staff] ?? "")])) : { ...emptyStaff });
    }
  }

  async function save(event: React.FormEvent) {
    event.preventDefault();
    if (busy) return;
    setBusy(true); setError(""); setSuccess("");
    try {
      const payload: Record<string, unknown> = kind === "doctors"
        ? { ...draft, department_id: Number(draft.department_id), consultation_fee: Number(draft.consultation_fee) }
        : { ...draft, department_id: draft.department_id ? Number(draft.department_id) : null };
      const shared = kind === "doctors" && (selected as Doctor | null)?.shared;
      const body = shared ? { consultation_fee: payload.consultation_fee } : payload;
      await request(`${kind}/${selected ? selected.id + "/" : ""}`, selected ? "PATCH" : "POST", body);
      setSuccess(`${kind === "doctors" ? "Doctor" : "Staff member"} ${selected ? "updated" : "created"}.`);
      setSelected(null);
      setDraft(kind === "doctors" ? { ...emptyDoctor } : { ...emptyStaff });
      await load();
    } catch (cause) { setError((cause as Error).message); }
    finally { setBusy(false); }
  }

  async function toggle(row: Doctor | Staff, active: boolean) {
    if (!active && !window.confirm(`Deactivate this ${kind === "doctors" ? "doctor's branch assignment" : "staff record"}? History will be preserved.`)) return;
    setBusy(true); setError(""); setSuccess("");
    try {
      await request(`${kind}/${row.id}/`, active ? "PATCH" : "DELETE", active ? { is_active: true } : undefined);
      if (selected?.id === row.id) choose(null);
      setSuccess(active ? "Record restored." : "Record deactivated. History was preserved.");
      await load();
    } catch (cause) { setError((cause as Error).message); }
    finally { setBusy(false); }
  }

  const rows = kind === "doctors" ? doctors : staff;
  return <main className="wrap blockSpace directoryCms">
    <div className="row directoryCmsHeader"><div><span className="eyebrow">{branchName} workspace</span><h1>Directory CMS</h1><p>Manage doctors and staff assigned to your branch.</p></div><button className="link" onClick={() => load()} disabled={busy}><RefreshCw size={16} /> Refresh</button></div>
    <nav className="directoryTabs" aria-label="Directory CMS sections">
      {(["doctors", "staff"] as Kind[]).map(tab => <button key={tab} type="button" className={kind === tab ? "active" : ""} onClick={() => { setKind(tab); setQuery(""); setSelected(null); setDraft(tab === "doctors" ? { ...emptyDoctor } : { ...emptyStaff }); setSuccess(""); }}>{tab === "doctors" ? "Doctors" : "Staff"}</button>)}
    </nav>
    <p className="directoryNote">Staff directory records do not create Supabase Auth accounts or grant login roles.</p>
    {error && <p className="warning" role="alert">{error}</p>}{success && <p className="saved" role="status">{success}</p>}
    <div className="directoryGrid">
      <section className="box" aria-label={`${kind} directory`}>
        <div className="row"><h2>{kind === "doctors" ? "Doctors" : "Staff"}</h2><button type="button" className="btn" onClick={() => choose(null)}>Add {kind === "doctors" ? "doctor" : "staff"}</button></div>
        <label>Search {kind}<input type="search" value={query} onChange={event => setQuery(event.target.value)} placeholder="Name, code or email" /></label>
        {loading ? <p role="status">Loading {kind}…</p> : rows.length === 0 ? <p>No records match this search.</p> : rows.map(row => {
          const doctor = kind === "doctors" ? row as Doctor : null;
          const member = kind === "staff" ? row as Staff : null;
          const active = doctor ? doctor.assignment_active : Boolean(member?.is_active);
          return <article className="directoryRow" key={row.id}>
            <div><strong>{row.full_name}</strong><small>{doctor ? `${doctor.doctor_code} · ${doctor.department_name}` : `${member?.staff_code} · ${member?.role.replaceAll("_", " ")}`}</small><small>{active ? "Active at this branch" : "Inactive at this branch"}</small></div>
            <div className="row"><button type="button" className="link" onClick={() => choose(row)}>Edit</button><button type="button" className="link" disabled={busy} onClick={() => toggle(row, !active)}>{active ? "Deactivate" : <><RotateCcw size={15} /> Restore</>}</button></div>
          </article>;
        })}
      </section>
      <section className="box" aria-label="Directory editor"><h2>{selected ? "Edit" : "Add"} {kind === "doctors" ? "doctor" : "staff member"}</h2>
        {kind === "doctors" && (selected as Doctor | null)?.shared && <p className="directoryNote">This doctor also serves another branch. You can update your branch consultation fee; shared profile details require an administrator.</p>}
        <form onSubmit={save} className="directoryForm">
          <label>Full name<input required maxLength={kind === "doctors" ? 150 : 120} disabled={Boolean(kind === "doctors" && (selected as Doctor | null)?.shared)} value={draft.full_name || ""} onChange={e => setDraft({ ...draft, full_name: e.target.value })} /></label>
          {kind === "doctors" ? <>
            <label>Doctor code<input required maxLength={30} disabled={Boolean((selected as Doctor | null)?.shared)} value={draft.doctor_code || ""} onChange={e => setDraft({ ...draft, doctor_code: e.target.value })} /></label>
            <label>Registration number<input required maxLength={100} disabled={Boolean((selected as Doctor | null)?.shared)} value={draft.registration_number || ""} onChange={e => setDraft({ ...draft, registration_number: e.target.value })} /></label>
          </> : <label>Role<select value={draft.role || "reception"} onChange={e => setDraft({ ...draft, role: e.target.value })}>{roles.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>}
          <label>Department<select required={kind === "doctors"} disabled={Boolean(kind === "doctors" && (selected as Doctor | null)?.shared)} value={draft.department_id || ""} onChange={e => setDraft({ ...draft, department_id: e.target.value })}><option value="">{kind === "doctors" ? "Choose a department" : "No department"}</option>{departments.map(department => <option key={department.id} value={department.id}>{department.name}</option>)}</select></label>
          {kind === "doctors" && <>
            <label>Qualification<textarea disabled={Boolean((selected as Doctor | null)?.shared)} maxLength={1000} value={draft.qualification || ""} onChange={e => setDraft({ ...draft, qualification: e.target.value })} /></label>
            <label>Specialization<input disabled={Boolean((selected as Doctor | null)?.shared)} maxLength={150} value={draft.specialization || ""} onChange={e => setDraft({ ...draft, specialization: e.target.value })} /></label>
            <label>Biography<textarea disabled={Boolean((selected as Doctor | null)?.shared)} maxLength={4000} value={draft.biography || ""} onChange={e => setDraft({ ...draft, biography: e.target.value })} /></label>
          </>}
          <label>Email<input type="email" required={kind === "staff"} disabled={Boolean(kind === "doctors" && (selected as Doctor | null)?.shared)} maxLength={254} value={draft.email || ""} onChange={e => setDraft({ ...draft, email: e.target.value })} /></label>
          <label>Phone<input type="tel" disabled={Boolean(kind === "doctors" && (selected as Doctor | null)?.shared)} maxLength={kind === "doctors" ? 20 : 30} value={draft.phone || ""} onChange={e => setDraft({ ...draft, phone: e.target.value })} /></label>
          {kind === "doctors" && <label>Branch consultation fee (৳)<input type="number" required min="0" max="1000000" step="1" value={draft.consultation_fee || ""} onChange={e => setDraft({ ...draft, consultation_fee: e.target.value })} /></label>}
          <button className="btn" disabled={busy || loading}>{busy ? "Saving…" : "Save"}</button>
        </form>
      </section>
    </div>
  </main>;
}
