import { useEffect, useRef, useState } from "react";
import { Home, when, api, Visit } from "./api";
import { MessageSquare, Printer, X } from "lucide-react";
type Props = { home: Home; nav: (s: string) => void };
type Ticket = {
  id: number;
  topic: string;
  branch__name: string;
  message: string;
  answer: string;
  created: string;
};
export function ContactForm({ home, nav }: Props) {
  const [sending, wait] = useState(false),
    [error, fail] = useState(""),
    [done, finish] = useState(false);
  const key = useRef("");
  if (home.user?.role === "manager")
    return (
      <button className="btn" onClick={() => nav("Support")}>
        Manage branch enquiries
      </button>
    );
  if (home.user && home.user.role !== "patient") return null;
  return (
    <article className="inquiry">
      <div>
        <MessageSquare />
        <h3>Ask a branch</h3>
        <p>
          Send an appointment, billing or service question to the branch
          manager. Replies appear in your portal.
        </p>
      </div>
      {!home.user ? (
        <button className="btn" onClick={() => nav("Support")}>
          Sign in to send a question
        </button>
      ) : done ? (
        <div role="status">
          <h3>Question sent</h3>
          <button className="link" onClick={() => nav("Support")}>
            View requests →
          </button>
        </div>
      ) : (
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            wait(true);
            fail("");
            try {
              key.current ||= crypto.randomUUID();
              await api(
                "support/",
                home.csrf,
                Object.fromEntries(new FormData(e.currentTarget)),
                key.current,
              );
              finish(true);
            } catch (e) {
              fail((e as Error).message);
            } finally {
              wait(false);
            }
          }}
        >
          <label>
            Branch
            <select name="branch">
              {home.branches.map((b) => (
                <option value={b.id} key={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Topic
            <select name="topic">
              {["Appointments", "Billing", "Diagnostics", "General"].map(
                (t) => (
                  <option key={t}>{t}</option>
                ),
              )}
            </select>
          </label>
          <label>
            Question
            <textarea
              required
              name="message"
              rows={3}
              maxLength={1000}
              placeholder="Use fictional details only"
            />
          </label>
          <button disabled={sending} className="btn">
            Send question
          </button>
          {error && <p role="alert">{error}</p>}
        </form>
      )}
    </article>
  );
}
export function Support({ home, nav }: Props) {
  const [tickets, set] = useState<Ticket[]>(),
    [error, fail] = useState(""),
    [busy, wait] = useState(false),
    [filter, choose] = useState("All");
  const manager = home.user?.role === "manager";
  const seq = useRef(0);
  async function load(body?: object) {
    const id = ++seq.current;
    try {
      const r = await api<Ticket[]>("support/", home.csrf, body);
      if (seq.current === id) {
        set(r);
        fail("");
      }
    } catch (e) {
      fail((e as Error).message);
    }
  }
  useEffect(() => {
    load();
    const i = setInterval(() => {
      if (!busy) load();
    }, 10000);
    return () => clearInterval(i);
  }, [busy]);
  const shown = tickets?.filter(
    (t) => filter === "All" || (filter === "Pending") === !t.answer,
  );
  return (
    <>
      <div className="row">
        <div className="chips">
          {["All", "Pending", "Answered"].map((t) => (
            <button
              className={t === filter ? "selected" : ""}
              key={t}
              onClick={() => choose(t)}
            >
              {t}
            </button>
          ))}
        </div>
        {!manager && (
          <button className="link" onClick={() => nav("Contact")}>
            New question →
          </button>
        )}
      </div>
      {error && <p role="alert">{error}</p>}
      {!tickets && !error && <p>Loading requests…</p>}
      {shown?.length === 0 && <article>No requests in this view.</article>}
      {shown?.map((t) => (
        <article key={t.id}>
          <span className="tag">{t.answer ? "Answered" : "Pending"}</span>
          <h3>
            #{t.id} · {t.topic}
          </h3>
          <small>
            {t.branch__name} · {when(t.created)}
          </small>
          <p>{t.message}</p>
          {t.answer ? (
            <div className="result">
              <strong>Branch reply</strong>
              <p>{t.answer}</p>
            </div>
          ) : (
            manager && (
              <form
                onSubmit={async (e) => {
                  e.preventDefault();
                  wait(true);
                  await load({
                    id: t.id,
                    answer: new FormData(e.currentTarget).get("answer"),
                  });
                  wait(false);
                }}
              >
                <label>
                  Reply
                  <textarea name="answer" required maxLength={1000} />
                </label>
                <button className="btn" disabled={busy}>
                  Send reply
                </button>
              </form>
            )
          )}
        </article>
      ))}
    </>
  );
}
export function DocumentView({
  v,
  report,
  close,
}: {
  v: Visit;
  report?: Visit["reports"][number];
  close: () => void;
}) {
  return (
    <dialog
      className="printDoc"
      ref={(e) => {
        if (e && !e.open) e.showModal();
      }}
      onCancel={close}
    >
      <div className="row">
        <strong>MedLife</strong>
        <button aria-label="Close document" onClick={close}>
          <X />
        </button>
      </div>
      <h3>
        {report
          ? "Diagnostic report #" + report.id
          : "Consultation statement #" + v.id}
      </h3>
      <p>
        {v.patient} · ML-{v.code}
      </p>
      <small>
        {v.doctor} · {v.branch}
        <br />
        {when(v.start)}
      </small>
      {report ? (
        <div className="result">
          <strong>
            {report.test} · {report.state}
          </strong>
          <p>{report.result}</p>
        </div>
      ) : (
        <>
          <div className="line row">
            <strong>Consultation · {v.state}</strong>৳
            {v.fee +
              (v.state === "Cancelled"
                ? 0
                : (v.entries || [])
                    .filter((e) => e.kind === "Discount")
                    .reduce((n, e) => n + e.amount, 0))}
          </div>
          {v.entries?.map((e, i) => (
            <div key={i} className="line row">
              <span>
                {e.kind}
                <small>{when(e.date)}</small>
              </span>
              ৳{Math.abs(e.amount)}
            </div>
          ))}
          <div className="line row">
            Net charges <strong>৳{v.fee}</strong>
          </div>
          <div className="line row">
            Net paid <strong>৳{v.paid}</strong>
          </div>
          <h3>
            {v.paid > v.fee ? "Refund due" : "Balance due"} · ৳
            {Math.abs(v.fee - v.paid)}
          </h3>
        </>
      )}
      <p>Fictional demonstration · Bangladesh time</p>
      <button className="btn" onClick={() => window.print()}>
        <Printer size={17} />
        Print or save PDF
      </button>
    </dialog>
  );
}
