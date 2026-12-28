import { useState, useEffect } from "react";
import { Home, Data, when, api, Visit } from "./api";
import {
  ArrowUpRight,
  Bell,
  CalendarDays,
  ClipboardList,
  FileCheck,
  Clock,
  Wallet,
  Activity,
} from "lucide-react";
export function Profile({ home }: { home: Home }) {
  type Account = {
    name: string;
    phone: string | null;
    email: string;
    dob: string;
    code: number;
  };
  const [a, set] = useState<Account>(),
    [message, show] = useState("");
  useEffect(() => {
    api<Account>("profile/")
      .then(set)
      .catch((e) => show(e.message));
  }, []);
  return (
    <article>
      {a && (
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              set(
                await api<Account>(
                  "profile/",
                  home.csrf,
                  Object.fromEntries(new FormData(e.currentTarget)),
                ),
              );
              show("Contact saved.");
            } catch (e) {
              show((e as Error).message);
            }
          }}
        >
          <div className="eyebrow">
            {a.code ? "ML-" + a.code : home.user?.role}
          </div>
          <h3>{a.name}</h3>
          <p>{a.email}</p>
          {a.code && (
            <>
              <p>Birth date · {a.dob}</p>
              <label>
                Contact number
                <input
                  type="tel"
                  name="phone"
                  defaultValue={a.phone || ""}
                  required
                />
              </label>
              <button className="btn">Save contact</button>
            </>
          )}
        </form>
      )}
      <p role="status">{message}</p>
    </article>
  );
}
export function Queue({ v }: { v: Visit }) {
  return (
    <div className="tracker">
      <div className="row">
        <strong>
          {v.state === "Called"
            ? "Please go to the consultation room"
            : v.state === "Skipped"
              ? "Contact reception for recall"
              : v.state === "Consulting"
                ? "Consultation in progress"
                : "Checked in"}
        </strong>
        <Activity size={21} />
      </div>
      <div className="summary">
        {[
          ["Your serial", v.serial],
          ["Serving", v.now || "—"],
          ["Waiting ahead", v.ahead ?? "—"],
        ].map(([label, n]) => (
          <div key={label}>
            <small>{label}</small>
            <b>{n}</b>
          </div>
        ))}
      </div>
      {v.ahead !== null && (
        <p>Estimated wait · {(v.ahead + (v.now ? 1 : 0)) * 15} min</p>
      )}
    </div>
  );
}
export function Overview({
  home,
  data,
  nav,
}: {
  home: Home;
  data: Data;
  nav: (s: string) => void;
}) {
  const role = home.user!.role,
    v = data.visits;
  const working = v
    .filter((r) =>
      ["Waiting", "Called", "Consulting", "Skipped"].includes(r.state),
    )
    .reverse();
  const next = v
    .filter((r) => r.state === "Booked" && Date.parse(r.start) > Date.now())
    .reverse();
  const reports = v.flatMap((r) => r.reports);
  const lab = role === "lab" || role === "reviewer";
  const money = role === "finance" || role === "manager";
  const amount = (paid: boolean) =>
    "৳" +
    v
      .reduce(
        (sum, r) => sum + (paid ? r.paid : Math.max(r.fee - r.paid, 0)),
        0,
      )
      .toLocaleString();
  const stats: [string, string | number, string][] = lab
    ? [
        [
          "To collect",
          reports.filter((r) => r.state === "Ordered").length,
          "Collection",
        ],
        [
          "Processing",
          reports.filter((r) => r.state === "Processing").length,
          "Processing",
        ],
        [
          "Under review",
          reports.filter((r) => r.state === "Review").length,
          "Review",
        ],
      ]
    : money
      ? [
          ["Net received", amount(true), "Bills"],
          ["Outstanding", amount(false), "Outstanding"],
          ["Consultations", v.length, "Appointments"],
        ]
      : [
          ["Upcoming", next.length, "Appointments"],
          ["In queue", working.length, "Queue"],
          role === "reception"
            ? [
                "Completed",
                v.filter((r) => r.state === "Completed").length,
                "Appointments",
              ]
            : ["Reports", reports.length, "Reports"],
        ];
  const links: Record<string, string[]> = {
    patient: ["Appointments", "Reports", "Bills", "Notifications"],
    doctor: ["Queue", "Sessions", "Reports"],
    reception: ["Patients", "Appointments", "Queue"],
    lab: ["Collection", "Processing", "Reports"],
    reviewer: ["Review", "Published"],
    finance: ["Bills", "Outstanding", "Transactions"],
    manager: ["Sessions", "Audit", "Analytics"],
  };
  const first = working[0] || next[0];
  return (
    <>
      <div className="summary">
        {stats.map(([label, n, to], i) => {
          const Icon = (
            money
              ? [Wallet, ClipboardList, CalendarDays]
              : lab
                ? [ClipboardList, Clock, FileCheck]
                : [CalendarDays, Activity, FileCheck]
          )[i];
          return (
            <button className="metric" key={label} onClick={() => nav(to)}>
              <Icon />
              <small>{label}</small>
              <strong>{n}</strong>
            </button>
          );
        })}
      </div>
      <article className="focus">
        <div className="eyebrow">
          {role === "patient" ? "Your next visit" : role + " workspace"}
        </div>
        {lab ? (
          <>
            <h3>
              {
                reports.filter((r) =>
                  role === "reviewer"
                    ? r.state === "Review"
                    : ["Ordered", "Processing"].includes(r.state),
                ).length
              }{" "}
              tests need attention
            </h3>
            <button
              className="link"
              onClick={() => nav(role === "lab" ? "Reports" : "Review")}
            >
              Open worklist →
            </button>
          </>
        ) : money ? (
          <>
            <h3>
              {home.branches.find((b) => b.id === home.user?.branch)?.name}{" "}
              branch
            </h3>
            <p>
              {v.filter((r) => r.state === "Completed").length} completed visits
              · {working.length} in queue
            </p>
            <button
              className="link"
              onClick={() =>
                nav(role === "manager" ? "Analytics" : "Outstanding")
              }
            >
              View details →
            </button>
          </>
        ) : first ? (
          <>
            <h3>{role === "patient" ? first.doctor : first.patient}</h3>
            <p>
              {when(first.start)} · {first.branch} · {first.state}
            </p>
            {role === "patient" && first.serial && <Queue v={first} />}
            <button
              className="link"
              onClick={() => nav(working.length ? "Queue" : "Appointments")}
            >
              View {working.length ? "queue" : "appointments"} →
            </button>
          </>
        ) : (
          <h3>No active visits</h3>
        )}
      </article>
      <div className="shortcut">
        {links[role].map((t) => (
          <button key={t} onClick={() => nav(t)}>
            {t}
            <ArrowUpRight size={18} />
          </button>
        ))}
      </div>
      {role === "patient" && (
        <article>
          <div className="row">
            <h3>Recent updates</h3>
            <Bell />
          </div>
          {!data.notices.length && <p>No updates yet.</p>}
          {data.notices.slice(0, 3).map((n, i) => (
            <div key={i} className="line">
              {n.message}
              <small>{when(n.created)}</small>
            </div>
          ))}
        </article>
      )}
    </>
  );
}
export function Analytics({ data }: { data: Data }) {
  const [range, setRange] = useState("All");
  const [doctor, select] = useState("");
  const names = [...new Set(data.visits.map((v) => v.doctor))];
  const calendar = (d: string) =>
    new Date(d).toLocaleDateString("sv-SE", { timeZone: "Asia/Dhaka" });
  const now = calendar(new Date().toISOString());
  const v = data.visits.filter(
    (v) =>
      (!doctor || doctor === v.doctor) &&
      (range === "All" ||
        (range === "Today"
          ? calendar(v.start) === now
          : calendar(v.start).slice(0, 7) === now.slice(0, 7))),
  );
  return (
    <article>
      <h3>Consultations by doctor</h3>
      <div className="tools">
        <label>
          Period
          <select value={range} onChange={(e) => setRange(e.target.value)}>
            {["All", "Today", "This month"].map((t) => (
              <option key={t}>{t}</option>
            ))}
          </select>
        </label>
        <label>
          Doctor
          <select value={doctor} onChange={(e) => select(e.target.value)}>
            <option value="">All doctors</option>
            {names.map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
        </label>
      </div>
      <p>
        {v.length} matching visits in the latest {data.visits.length} branch
        visits
      </p>
      {[...new Set(v.map((x) => x.doctor))].map((n) => {
        const items = v.filter((x) => x.doctor === n);
        return (
          <div className="line" key={n}>
            <div className="row">
              <strong>{n}</strong>
              {items.length} visits
            </div>
            <progress value={items.length} max={v.length} />
            <small>
              {items.filter((x) => x.state === "Completed").length} completed ·
              ৳{items.reduce((a, x) => a + x.paid, 0)} received
            </small>
          </div>
        );
      })}
    </article>
  );
}
