import { BookingStatus, dayOf } from "./BookingStatus";
import { DocumentView, Support } from "./Support";
import { useState, useEffect, useRef } from "react";
import { api, Home, Visit, Data, when } from "./api";
import { Overview, Profile, Queue, Analytics } from "./Overview";
import { CalendarPlus, RefreshCw } from "lucide-react";

type Props = {
  home: Home;
  page: string;
  nav: (s: string) => void;
  another: (doctor: number) => void;
  onChanged: () => Promise<void>;
  book: (id?: number, v?: Visit, pid?: number) => void;
};
export const tabs: Record<string, string[]> = {
  patient: [
    "Appointments",
    "Queue",
    "Reports",
    "Bills",
    "Notifications",
    "Support",
  ],
  reception: ["Appointments", "Queue", "Patients"],
  doctor: ["Appointments", "Queue", "Sessions", "Reports"],
  manager: [
    "Staff",
    "CMS",
    "Support",
    "Sessions",
    "Appointments",
    "Analytics",
    "Bills",
    "Outstanding",
    "Audit",
  ],
  lab: ["Collection", "Processing", "Review", "Reports"],
  reviewer: ["Review", "Published", "Collection", "Processing", "Reports"],
  finance: ["Bills", "Outstanding", "Transactions", "Appointments"],
};
export default function Desk({ home, page, nav, book, another, onChanged }: Props) {
  const u = home.user!,
    role = u.role;
  const [data, set] = useState<Data>(),
    [error, fail] = useState(""),
    [offline, down] = useState(false),
    [busy, wait] = useState(false);
  const [patients, found] =
    useState<{ id: number; name: string; dob: string }[]>();
  const [documentView, showDocument] = useState<{
    v: Visit;
    report?: Visit["reports"][number];
  }>();
  const [state, choose] = useState("");
  const [success, notice] = useState("");
  const [limit, moreRows] = useState(8);
  const matches = (text: string) =>
    text.toLowerCase().includes(search.trim().toLowerCase());
  const [search, filter] = useState("");
  const pending = useRef({ hash: "", key: "" }),
    sequence = useRef(0);
  async function load() {
    const id = ++sequence.current;
    try {
      const d = await api<Data>("desk/");
      if (id === sequence.current) {
        set(d);
        down(false);
      }
    } catch {
      if (id === sequence.current) down(true);
    }
  }
  useEffect(() => {
    load();
    const timer = setInterval(load, 5000);
    return () => clearInterval(timer);
  }, [home]);
  async function act(
    action: string,
    v?: Visit,
    more: Record<string, unknown> = {},
  ) {
    if (busy) return;
    const payload = { id: v?.id, version: v?.version, action, ...more };
    const hash = JSON.stringify(payload);
    if (pending.current.hash !== hash)
      pending.current = { hash, key: crypto.randomUUID() };
    wait(true);
    notice("");
    fail("");
    try {
      await api("change/", home.csrf, payload, pending.current.key);
      pending.current.hash = "";
      notice(action + " · Saved");
      ask(undefined);
      if (action === "Cancel") await onChanged();
      if (action === "Register") await lookup(String(more.phone));
    } catch (e) {
      fail((e as Error).message);
    } finally {
      await load();
      wait(false);
    }
  }
  async function lookup(phone: string) {
    try {
      found(await api("patients/?phone=" + encodeURIComponent(phone)));
      fail("");
    } catch (e) {
      fail((e as Error).message);
    }
  }
  const [dialog, ask] = useState<{
    action: string;
    v?: Visit;
    more?: Record<string, unknown>;
  }>();
  const panel =
    page === "Outstanding"
      ? "Bills"
      : ["Review", "Published", "Collection", "Processing"].includes(page)
        ? "Reports"
        : page;
  let rows = (data?.visits || []).filter((v) =>
    (
      v.patient +
      " " +
      v.doctor +
      " " +
      v.branch +
      " " +
      v.state +
      " ML-" +
      v.code +
      " " +
      v.reports.map((r) => r.test + " " + r.state).join(" ")
    )
      .toLowerCase()
      .includes(search.toLowerCase()),
  );
  if (panel === "Queue")
    rows = rows
      .filter((v) =>
        ["Waiting", "Called", "Consulting", "Skipped"].includes(v.state),
      )
      .reverse();
  if (page === "Outstanding") rows = rows.filter((v) => v.fee > v.paid);
  if (panel === "Reports")
    rows = rows
      .map((v) => ({
        ...v,
        reports: v.reports.filter(
          (r) =>
            page === "Reports" ||
            r.state === (page === "Collection" ? "Ordered" : page),
        ),
      }))
      .filter((v) => v.reports.length);
  const statuses = [
    ...new Set(
      rows.map((v) =>
        panel === "Bills"
          ? v.fee > v.paid
            ? "Due"
            : v.fee < v.paid
              ? "Refund due"
              : "Settled"
          : v.state,
      ),
    ),
  ];
  if (state)
    rows = rows.filter(
      (v) =>
        state ===
        (panel === "Bills"
          ? v.fee > v.paid
            ? "Due"
            : v.fee < v.paid
              ? "Refund due"
              : "Settled"
          : v.state),
    );
  const entries = (data?.visits || [])
    .flatMap((v) => v.entries?.map((e) => ({ ...e, patient: v.patient })) || [])
    .filter((e) =>
      matches([e.kind, e.patient, e.amount, when(e.date)].join(" ")),
    )
    .sort((a, b) => Date.parse(b.date) - Date.parse(a.date));
  const tableSearch = [
    "Staff",
    "Transactions",
    "Sessions",
    "Notifications",
    "Audit",
  ].includes(page);
  const staff = data?.staff?.filter((m) =>
    matches(
      [m.first_name, m.role, m.is_active ? "active" : "disabled"].join(" "),
    ),
  );
  const notices =
    data?.notices.filter((n) => matches(n.message + " " + when(n.created))) ||
    [];
  const events =
    data?.audit.filter((a) => matches(Object.values(a).join(" "))) || [];
  const sessions =
    data?.sessions
      .filter((s) => matches([s.doctor, s.branch, when(s.start)].join(" ")))
      .sort((a, b) => Date.parse(a.start) - Date.parse(b.start)) || [];
  return (
    <main className="wrap desk">
      <aside>
        <div className="eyebrow">{role}</div>
        <h3>{u.name}</h3>
        {["Overview", ...tabs[role], "Profile"].map((t) => (
          <button
            key={t}
            className={page === t ? "active" : ""}
            onClick={() => {
              filter("");
              nav(t);
            }}
          >
            {t}
          </button>
        ))}
        {u.admin && (
          <a className="link" href="/admin/">
            Administration ↗
          </a>
        )}
      </aside>
      <section>
        <div className="row">
          <h2>{page}</h2>
          {role === "patient" && (
            <button className="btn" onClick={() => book()}>
              <CalendarPlus size={17} />
              Book appointment
            </button>
          )}
        </div>
        {offline ? (
          <div role="alert" className="warning">
            Updates paused. Check your connection or sign in again.{" "}
            <button onClick={load}>Retry</button>
          </div>
        ) : (
          <small className="flex items-center gap-2">
            <RefreshCw size={14} />
            {data ? "Updates every 5 seconds" : "Loading…"}
          </small>
        )}
        {role === "patient" && page === "Overview" && home.bookings.map(b =>
          <article key={b.id}><strong>{home.doctors.find(d => d.id === b.doctor)?.name}</strong>
            <BookingStatus booking={b} home={home} another={() => another(b.doctor)} />
          </article>)}
        {success && (
          <div className="saved" role="status">
            {success}
            <button onClick={() => notice("")}>Dismiss</button>
          </div>
        )}
        {error && (
          <p className="warning" role="alert">
            {error}
          </p>
        )}
        {data && (
          <fieldset disabled={busy || offline}>
            {tableSearch && (
              <label>
                Search {page.toLowerCase()}
                <input
                  type="search"
                  value={search}
                  onChange={(e) => filter(e.target.value)}
                  placeholder={
                    page === "Sessions"
                      ? "Doctor, branch or date"
                      : "Filter records"
                  }
                />
              </label>
            )}
            {page === "Support" ? (
              <Support {...{ home, nav }} />
            ) : page === "Staff" ? (
              <article>
                <h3>
                  {home.branches.find((b) => b.id === u.branch)?.name} staff
                </h3>
                {!staff?.length ? (
                  <p>No matching staff.</p>
                ) : (
                  staff.map((member, i) => (
                    <div className="line row" key={i}>
                      <div>
                        <strong>{member.first_name}</strong>
                        <small>{member.role}</small>
                      </div>
                      <span className="tag">
                        {member.is_active ? "Active" : "Inactive"}
                      </span>
                    </div>
                  ))
                )}
              </article>
            ) : page === "Overview" ? (
              <Overview {...{ home, data, nav }} />
            ) : page === "Profile" ? (
              <Profile home={home} />
            ) : page === "Analytics" ? (
              <Analytics data={data} />
            ) : page === "Transactions" ? (
              entries.length ? (
                entries.map((e, i) => (
                  <article key={i}>
                    <div className="row">
                      <strong>
                        {e.patient} · {e.kind}
                      </strong>
                      ৳{Math.abs(e.amount)}
                    </div>
                    <small>{when(e.date)}</small>
                  </article>
                ))
              ) : (
                <article>No transactions yet.</article>
              )
            ) : panel === "Sessions" ? (
              <>
                {role === "manager" && (
                  <form
                    className="box"
                    onSubmit={(e) => {
                      e.preventDefault();
                      act(
                        "Schedule",
                        undefined,
                        Object.fromEntries(new FormData(e.currentTarget)),
                      );
                    }}
                  >
                    <h3>
                      New session ·{" "}
                      {home.branches.find((b) => b.id === u.branch)?.name}
                    </h3>
                    <select name="doctor" aria-label="Doctor">
                      {home.doctors.map((d) => (
                        <option key={d.id} value={d.id}>
                          {d.name}
                        </option>
                      ))}
                    </select>
                    <label>
                      Start in Bangladesh time
                      <input
                        type="datetime-local"
                        required
                        step={900}
                        name="start"
                      />
                    </label>
                    <label>
                      Number of 15-minute slots
                      <input
                        name="count"
                        type="number"
                        min="1"
                        max="32"
                        defaultValue="8"
                      />
                    </label>
                    <label>
                      Fee in BDT
                      <input name="fee" type="number" min="0" required />
                    </label>
                    <button className="btn">Create session</button>
                  </form>
                )}
                {!sessions.length && <article>No matching sessions.</article>}
                {sessions.slice(0, limit).map((s) => (
                  <article key={s.id}>
                    <strong>
                      {s.doctor} · {s.branch}
                    </strong>
                    <p>{when(s.start)}</p>
                    <button
                      className="link"
                      onClick={() => {
                        ask({ action: "Close session", more: { id: s.id } });
                      }}
                    >
                      Cancel session
                    </button>
                  </article>
                ))}
                {sessions.length > limit && (
                  <button className="link" onClick={() => moreRows(limit + 8)}>
                    Show more sessions
                  </button>
                )}
              </>
            ) : panel === "Patients" ? (
              <>
                <form
                  className="box"
                  onSubmit={(e) => {
                    e.preventDefault();
                    lookup(String(new FormData(e.currentTarget).get("phone")));
                  }}
                >
                  <h3>Search all branches</h3>
                  <input
                    name="phone"
                    required
                    placeholder="Exact phone number"
                  />
                  <button className="btn">Search</button>
                </form>
                {patients?.map((p) => (
                  <article key={p.id}>
                    <strong>
                      {p.name} · ML-{p.id}
                    </strong>
                    <p>{p.dob}</p>
                    <button
                      className="link"
                      onClick={() => book(0, undefined, p.id)}
                    >
                      Book visit
                    </button>
                  </article>
                ))}
                {patients && (
                  <form
                    className="box"
                    onSubmit={(e) => {
                      e.preventDefault();
                      act(
                        "Register",
                        undefined,
                        Object.fromEntries(new FormData(e.currentTarget)),
                      );
                    }}
                  >
                    <h3>No matching profile? Register a patient</h3>
                    <input name="name" placeholder="Full name" required />
                    <input name="phone" placeholder="Phone" required />
                    <label>
                      Birth date
                      <input name="dob" type="date" required />
                    </label>
                    <button className="btn">Register patient</button>
                  </form>
                )}
              </>
            ) : panel === "Notifications" ? (
              !notices.length ? (
                <article>No notifications yet.</article>
              ) : (
                notices.map((n, i) => (
                  <article key={i}>
                    {n.message}
                    <small>{when(n.created)}</small>
                    <button
                      className="link"
                      onClick={() =>
                        nav(
                          n.message.includes("request #")
                            ? "Support"
                            : /report|test/i.test(n.message)
                              ? "Reports"
                              : /refund|pay|discount/i.test(n.message)
                                ? "Bills"
                                : "Appointments",
                        )
                      }
                    >
                      View details →
                    </button>
                  </article>
                ))
              )
            ) : panel === "Audit" ? (
              !events.length ? (
                <article>No activity yet.</article>
              ) : (
                events.map((a, i) => (
                  <article key={i}>
                    {a.actor__first_name} · {a.action} · {a.target} {a.reason}
                    <small>{when(a.created)}</small>
                  </article>
                ))
              )
            ) : (
              <>
                <input
                  value={search}
                  aria-label="Filter records"
                  placeholder="Search name, patient ID, branch, test or status"
                  onChange={(e) => {
                    filter(e.target.value);
                    choose("");
                    moreRows(8);
                  }}
                />
                {panel !== "Reports" && (
                  <div className="chips">
                    {[
                      "",
                      ...new Set([...statuses, ...(state ? [state] : [])]),
                    ].map((t) => (
                      <button
                        key={t}
                        aria-pressed={state === t}
                        className={state === t ? "selected" : ""}
                        onClick={() => choose(t)}
                      >
                        {t || "All"}
                      </button>
                    ))}
                  </div>
                )}
                {!rows.length && (
                  <article>
                    No matching records.{" "}
                    {panel === "Queue" && "Your serial appears after check-in."}
                  </article>
                )}
                {rows.slice(0, limit).map((v) => (
                  <article key={v.id}>
                    <div className="row">
                      <strong>
                        {role === "patient"
                          ? v.doctor
                          : v.patient + " · ML-" + v.code}
                      </strong>
                      {role === "patient" && v.state !== "Cancelled" && panel === "Appointments"
                        ? <BookingStatus booking={{id:v.id, state:v.state, doctor:v.doctor_id, start:v.start, day:dayOf(v.start), branch:home.branches.find(b => b.name === v.branch)?.id}} home={home} another={() => another(v.doctor_id)} />
                        : <span className="tag">{v.state}</span>}
                    </div>
                    <p>
                      {role !== "patient" && v.doctor + " · "}
                      {v.branch} · {when(v.start)}
                    </p>
                    {v.serial &&
                      ["Waiting", "Called", "Consulting", "Skipped"].includes(
                        v.state,
                      ) && <Queue v={v} />}
                    <div className="flex flex-wrap gap-3">
                      {panel === "Appointments" &&
                        v.state === "Booked" &&
                        ["patient", "reception"].includes(role) && (
                          <>
                            <button
                              className="link"
                              onClick={() =>
                                book(
                                  v.doctor_id,
                                  v,
                                )
                              }
                            >
                              Reschedule
                            </button>
                            <button
                              className="link"
                              onClick={() => ask({ action: "Cancel", v })}
                            >
                              Cancel
                            </button>
                            {role === "reception" &&
                              ["Check in", "No show"].map((a) => (
                                <button
                                  key={a}
                                  className="btn"
                                  onClick={() => act(a, v)}
                                >
                                  {a}
                                </button>
                              ))}
                          </>
                        )}
                      {role === "doctor" &&
                        panel !== "Reports" &&
                        (
                          {
                            Waiting: ["Call"],
                            Called: ["Start", "Skip"],
                            Skipped: ["Recall"],
                            Consulting: ["Order test", "Complete"],
                            Completed: ["Order test"],
                          } as Record<string, string[]>
                        )[v.state]?.map((a) => (
                          <button
                            className="btn"
                            key={a}
                            onClick={() => {
                              if (a === "Order test") {
                                ask({ action: a, v });
                              } else act(a, v);
                            }}
                          >
                            {a}
                          </button>
                        ))}
                    </div>
                    {panel === "Reports" &&
                      v.reports.map((r) => (
                        <div key={r.id} className="result">
                          <strong>
                            {r.test} · {r.state}
                          </strong>
                          <p>{r.result}</p>
                          {(role === "lab" && r.state === "Ordered"
                            ? ["Collect"]
                            : role === "lab" && r.state === "Processing"
                              ? ["Submit"]
                              : role === "reviewer" && r.state === "Review"
                                ? ["Return", "Publish"]
                                : []
                          ).map((a) => (
                            <button
                              key={a}
                              className="link"
                              onClick={() => {
                                ask({ action: a, v, more: { report: r.id } });
                              }}
                            >
                              {a}
                            </button>
                          ))}
                          {r.state === "Published" && (
                            <button
                              className="link"
                              onClick={() => showDocument({ v, report: r })}
                            >
                              Open report
                            </button>
                          )}
                          {role === "patient" && r.state === "Published" && (
                            <a
                              className="link"
                              download={"report-" + r.id + ".txt"}
                              href={
                                "data:text/plain;charset=utf-8," +
                                encodeURIComponent(
                                  "MedLife · Fictional report\n" +
                                    r.test +
                                    "\n" +
                                    r.result,
                                )
                              }
                            >
                              Download report
                            </a>
                          )}
                        </div>
                      ))}
                    {panel === "Bills" && (
                      <>
                        <p>
                          Fee ৳{v.fee} · Paid ৳{v.paid} ·{" "}
                          {v.fee >= v.paid ? "Due" : "Refund due"} ৳
                          {Math.abs(v.fee - v.paid)}
                        </p>
                        {v.entries?.map((e, i) => (
                          <small key={i}>
                            {when(e.date)} · {e.kind} ৳{Math.abs(e.amount)}
                          </small>
                        ))}
                        <button
                          className="link"
                          onClick={() => showDocument({ v })}
                        >
                          View statement
                        </button>
                        {role === "finance" &&
                          ["Pay", "Refund", "Discount"].map((a) => (
                            <button
                              key={a}
                              className="link"
                              onClick={() => {
                                ask({ action: a, v });
                              }}
                            >
                              {a}
                            </button>
                          ))}
                      </>
                    )}
                  </article>
                ))}
                {rows.length > limit && (
                  <button className="link" onClick={() => moreRows(limit + 8)}>
                    Show more records ({rows.length - limit})
                  </button>
                )}
              </>
            )}
          </fieldset>
        )}
      </section>
      {documentView && (
        <DocumentView {...documentView} close={() => showDocument(undefined)} />
      )}
      {dialog && (
        <dialog
          ref={(el) => {
            if (el && !el.open) el.showModal();
          }}
          onCancel={() => ask(undefined)}
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              act(dialog.action, dialog.v, {
                ...dialog.more,
                ...Object.fromEntries(new FormData(e.currentTarget)),
              });
            }}
          >
            <h3>
              {dialog.action === "Cancel"
                ? "Cancel appointment"
                : dialog.action}
            </h3>
            <p>
              {dialog.v
                ? dialog.v.patient + " · " + when(dialog.v.start)
                : "All unfinished visits in this session will be cancelled."}
            </p>
            {["Pay", "Refund", "Discount"].includes(dialog.action) && (
              <label>
                Amount in BDT
                <input type="number" min="1" name="amount" required />
              </label>
            )}
            {["Pay", "Refund", "Discount", "Close session"].includes(
              dialog.action,
            ) && (
              <label>
                Reason or reference
                <input name="reason" maxLength={100} required />
              </label>
            )}
            {dialog.action === "Order test" && (
              <label>
                Test name
                <input name="test" required maxLength={80} />
              </label>
            )}
            {dialog.action === "Submit" && (
              <label>
                Report findings
                <textarea name="result" rows={6} maxLength={2000} required />
              </label>
            )}
            {dialog.action === "Publish" && (
              <p>The patient will be able to read and download the results.</p>
            )}
            <div className="row">
              <button
                type="button"
                onClick={() => {
                  ask(undefined);
                  fail("");
                }}
              >
                Go back
              </button>
              {error && (
                <p className="warning" role="alert">
                  {error}
                </p>
              )}
              <button className="btn" disabled={busy}>
                Confirm {dialog.action.toLowerCase()}
              </button>
            </div>
          </form>
        </dialog>
      )}
    </main>
  );
}
