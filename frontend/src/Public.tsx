import { ContactForm } from "./Support";
import { BookingStatus, bookingDays, dayOf, dayLabel } from "./BookingStatus";
import { useState } from "react";
import { Home, when, date, time } from "./api";
import {
  MapPin,
  ArrowRight,
  Microscope,
  HeartPulse,
  Stethoscope,
  Baby,
  FlaskConical,
  ClipboardCheck,
  Files,
} from "lucide-react";
export const publicPages = [
  "Home",
  "Doctors",
  "Departments",
  "Diagnostics",
  "Branches",
  "About",
  "Contact",
  "Booking",
];
export function isPublic(p: string) {
  return (
    publicPages.includes(p) ||
    /^(Doctor\/\d+(\/\d+)?|Branch\/\d+|Departments\/[^/]+|Diagnostics\/[A-Z]+)$/.test(
      p,
    )
  );
}
export const tests = [
  ["Complete blood count", "Blood", "CBC"],
  ["Blood glucose", "Blood", "GLU"],
  ["Urine analysis", "Urine", "UA"],
  ["Thyroid stimulating hormone", "Blood", "TSH"],
  ["Lipid profile", "Blood", "LIP"],
  ["Liver function panel", "Blood", "LFT"],
];
const descriptions: Record<string, string> = {
  "General Medicine": "General consultations and follow-up visits for adults.",
  Cardiology: "Heart health consultations and ongoing cardiac care.",
  Pediatrics: "Consultations for infants, children and adolescents.",
};
type Props = {
  home: Home;
  page: string;
  nav: (p: string) => void;
  reserve: (doctor: number, branch: number, start?: number) => void;
};
export default function Public({ home, page, nav, reserve }: Props) {
  const { doctors, branches, slots } = home;
  const [kind, id, locationId] = page.split("/");
  const doc = doctors.find((d) => d.id === Number(id) && kind === "Doctor"),
    center = branches.find((b) => b.id === Number(id) && kind === "Branch");
  const [branch, locate] = useState(center?.id || Number(locationId) || 0),
    [specialty, set] = useState(
      kind === "Departments"
        ? doctors.find((d) => encodeURIComponent(d.specialty) === id)
            ?.specialty || ""
        : "",
    ),
    [day, pick] = useState(""),
    [query, search] = useState(
      kind === "Diagnostics" ? tests.find((t) => t[2] === id)?.[0] || "" : "",
    );
  const specialties = [...new Set(doctors.map((d) => d.specialty))];
  const available = slots.filter(
    (s) => (!branch || branch === s.branch) && (!doc || s.doctor === doc.id),
  );
  const relevant = home.bookings.filter(b => !doc || b.doctor === doc.id);
  const days = bookingDays(available, relevant);
  function selectedDay(id: number) {
    return day || bookingDays(available.filter(s => s.doctor === id), relevant.filter(b => b.doctor === id))[0];
  }
  function booked(id: number) {
    return relevant.find(b => b.doctor === id && b.day === selectedDay(id));
  }
  function another(id: number) {
    const options = bookingDays(available.filter(s => s.doctor === id), []);
    const next = options.find(d => !relevant.some(b => b.doctor === id && b.day === d));
    if (next) pick(next);
    else document.getElementById("directory-date")?.focus();
  }
  const matches = (s: string) =>
    s.toLowerCase().includes(query.trim().toLowerCase());
  const list = doctors.filter(
    (d) =>
      (!specialty || specialty === d.specialty) &&
      matches(d.name + " " + d.specialty),
  );
  const title =
    doc?.name ||
    center?.name ||
    (
      {
        Doctors: "Find your doctor",
        Booking: "Choose your appointment",
        Diagnostics: "Diagnostic tests",
        Departments: "Medical departments",
        Branches: "Find a branch",
        About: "About MedLife",
        Contact: "Contact & support",
      } as Record<string, string>
    )[kind];
  if (!title)
    return (
      <main className="wrap blockSpace">
        <h2>Page unavailable</h2>
        <button className="link" onClick={() => nav("Home")}>
          Back home
        </button>
      </main>
    );
  return (
    <main className="directory">
      <section className="tint">
        <div className="wrap">
          <div className="eyebrow">
            <button onClick={() => nav("Home")}>MedLife</button> / {kind}
          </div>
          <h1>{title}</h1>
          <p>
            {doc?.specialty ||
              center?.address ||
              "Care across our Bangladesh network"}
          </p>
        </div>
      </section>
      <section className="wrap content">
        {["Doctors", "Booking", "Branch", "Doctor", "Departments"].includes(
          kind,
        ) && (
          <>
            {doc && (
              <article className="bio">
                <div
                  className="portrait"
                  style={{ backgroundPosition: doc.portrait * 50 + "% center" }}
                />
                <div>
                  <div className="eyebrow">Consultation</div>
                  <h3>{doc.specialty}</h3>
                  <p>{descriptions[doc.specialty]}</p>
                  <p>15 minutes per appointment · Pay at reception</p>
                </div>
              </article>
            )}
            {kind === "Departments" && !specialty && (
              <div className="cards">
                {specialties.map((s, i) => {
                  const Icon = [Stethoscope, HeartPulse, Baby][i % 3];
                  return (
                    <article key={s}>
                      <Icon />
                      <h3>{s}</h3>
                      <p>{descriptions[s]}</p>
                      <button
                        className="link"
                        onClick={() =>
                          nav("Departments/" + encodeURIComponent(s))
                        }
                      >
                        Find specialists <ArrowRight size={16} />
                      </button>
                    </article>
                  );
                })}
              </div>
            )}
            {(kind !== "Departments" || specialty) && (
              <>
                <div className="tools">
                  {!doc && (
                    <label>
                      Doctor name
                      <input
                        type="search"
                        placeholder="Search doctors"
                        value={query}
                        onChange={(e) => search(e.target.value)}
                      />
                    </label>
                  )}
                  {!center && (
                    <label>
                      Branch
                      <select
                        onChange={(e) => {
                          locate(+e.target.value);
                          pick("");
                        }}
                        value={branch}
                      >
                        <option value={0}>All branches</option>
                        {branches.map((b) => (
                          <option key={b.id} value={b.id}>
                            {b.name}
                          </option>
                        ))}
                      </select>
                    </label>
                  )}
                  {!doc && (
                    <label>
                      Department
                      <select
                        onChange={(e) => set(e.target.value)}
                        value={specialty}
                      >
                        <option value="">All departments</option>
                        {specialties.map((s) => (
                          <option key={s}>{s}</option>
                        ))}
                      </select>
                    </label>
                  )}
                  <label>
                    Date
                    <select id="directory-date" value={day} onChange={(e) => pick(e.target.value)}>
                      <option value="">Next available</option>
                      {days.map(
                        (d) => (
                          <option key={d} value={d}>{dayLabel(d)}{relevant.some(b => b.day === d) ? " · Booked" : ""}</option>
                        ),
                      )}
                    </select>
                  </label>
                </div>
                {!doc && (
                  <div className="cards">
                    {list.map((d) => {
                      const s = available.find(
                        (s) =>
                          s.doctor === d.id && dayOf(s.start) === selectedDay(d.id),
                      );
                      return (
                        <article key={d.id}>
                          <div
                            className="portrait"
                            style={{
                              backgroundPosition: d.portrait * 50 + "% center",
                            }}
                          />
                          <button
                            onClick={() =>
                              nav(
                                "Doctor/" + d.id + (branch ? "/" + branch : ""),
                              )
                            }
                          >
                            <h3>{d.name}</h3>
                          </button>
                          <p>{d.specialty}</p>
                          {booked(d.id) ? <BookingStatus booking={booked(d.id)!} home={home} another={() => another(d.id)} /> : <>
                          <small>
                            {s
                              ? branches.find((b) => b.id === s.branch)?.name +
                                " · ৳" +
                                s.fee
                              : "No slots for this selection"}
                          </small>
                          {s && (
                            <>
                              <strong>{when(s.start)}</strong>
                              <button
                                className="btn"
                                onClick={() => reserve(d.id, s.branch, s.id)}
                              >
                                {home.user && home.user.role !== "patient"
                                  ? home.user.role === "reception"
                                    ? "Choose a patient"
                                    : "Open workspace"
                                  : "Book this time"}
                              </button>
                            </>
                          )}
                          </>}
                          <button
                            className="link"
                            onClick={() =>
                              nav(
                                "Doctor/" + d.id + (branch ? "/" + branch : ""),
                              )
                            }
                          >
                            Profile & all times <ArrowRight size={16} />
                          </button>
                        </article>
                      );
                    })}
                  </div>
                )}
                {!doc && !list.length && (
                  <p>No doctors match. Try another name or department.</p>
                )}
                {doc && booked(doc.id) && <BookingStatus booking={booked(doc.id)!} home={home} another={() => another(doc.id)} />}
                {doc && !booked(doc.id) &&
                  branches
                    .filter((b) => !branch || b.id === branch)
                    .map((b) => {
                      const times = available.filter(
                        (s) =>
                          s.branch === b.id && dayOf(s.start) === selectedDay(doc.id),
                      );
                      const today = times.filter(
                        (s) => date(s.start) === date(times[0].start),
                      );
                      return (
                        <article key={b.id}>
                          <h3>
                            {b.name} · {b.address}
                          </h3>
                          <p>
                            {today.length
                              ? date(today[0].start) + " · Select a time"
                              : "No available appointments"}
                          </p>
                          <div className="chips">
                            {today.map((s) => (
                              <button
                                key={s.id}
                                onClick={() => reserve(doc.id, b.id, s.id)}
                              >
                                {time(s.start)} · ৳{s.fee}
                              </button>
                            ))}
                          </div>
                        </article>
                      );
                    })}
              </>
            )}
          </>
        )}
        {kind === "Branches" && (
          <div className="cards">
            {branches.map((b) => (
              <article key={b.id}>
                <MapPin />
                <h3>{b.name}</h3>
                <p>{b.address}</p>
                <button className="link" onClick={() => nav("Branch/" + b.id)}>
                  Doctors & availability <ArrowRight size={16} />
                </button>
              </article>
            ))}
          </div>
        )}
        {kind === "Diagnostics" && (
          <>
            <div className="row">
              <label>
                Search diagnostic tests
                <input
                  type="search"
                  value={query}
                  placeholder="Test, code or specimen"
                  onChange={(e) => search(e.target.value)}
                />
              </label>
              <button className="btn" onClick={() => nav("Reports")}>
                My reports
              </button>
            </div>
            <p>
              Tests are ordered during consultations. Confirm availability and
              fees with your center.
            </p>
            <div className="cards">
              {tests
                .filter((t) => matches(t.join(" ")))
                .map(([name, type, code]) => (
                  <article key={code}>
                    <FlaskConical />
                    <h3>{name}</h3>
                    <p>
                      {type} sample · {code}
                    </p>
                    <details>
                      <summary>How to access results</summary>
                      <p>
                        After your doctor orders {name}, reception will direct
                        you to collection. Open Reports to check progress and
                        download the published result.
                      </p>
                      <button className="link" onClick={() => nav("Contact")}>
                        Ask a branch
                      </button>
                    </details>
                    <button className="link" onClick={() => nav("Booking")}>
                      Find a consultation →
                    </button>
                  </article>
                ))}
            </div>
            {!tests.some((t) => matches(t.join(" "))) && (
              <p>No matching tests.</p>
            )}
          </>
        )}
        {kind === "About" && (
          <>
            <div className="bio">
              <img src="/care.png" alt="A consultation" />
              <div>
                <h2>One patient record across branches</h2>
                <p>
                  At MedLife you can choose a specialist, check in at reception
                  and follow your turn from your phone. Your visits and
                  published reports stay together when you switch centers.
                </p>
                <button className="link" onClick={() => nav("Branches")}>
                  Explore our centers →
                </button>
              </div>
            </div>
            <div className="cards">
              {[ClipboardCheck, Microscope, Files].map((Icon, i) => (
                <article key={i}>
                  <Icon />
                  <h3>
                    {["Book a visit", "Track a test", "Read a report"][i]}
                  </h3>
                  <button
                    className="link"
                    onClick={() =>
                      nav(["Booking", "Diagnostics", "Reports"][i])
                    }
                  >
                    Get started →
                  </button>
                </article>
              ))}
            </div>
          </>
        )}
        {kind === "Contact" && (
          <>
            <ContactForm home={home} nav={nav} />
            <h3>Visit a reception desk</h3>
            <div className="cards">
              {branches.map((b) => (
                <article key={b.id}>
                  <MapPin />
                  <h3>{b.name}</h3>
                  <p>{b.address}</p>
                  <button
                    className="link"
                    onClick={() => nav("Branch/" + b.id)}
                  >
                    View branch →
                  </button>
                </article>
              ))}
            </div>
            <h3>Common questions</h3>
            {(home.cms?.faqs.length ? home.cms.faqs.map(f => [f.question, f.answer, f.category || "Contact"]) : [
              [
                "How can I change my booking?",
                "Open Appointments and select Reschedule for an unpaid booking. For a paid visit, contact the desk.",
                "Appointments",
              ],
              [
                "When will I get my serial?",
                "Reception assigns a serial at check-in on the appointment date.",
                "Queue",
              ],
              [
                "Where is my test result?",
                "Your report becomes available after a reviewer publishes it.",
                "Reports",
              ],
            ]).map(([q, a, t]) => (
              <details key={q}>
                <summary>{q}</summary>
                <p>{a}</p>
                <button className="link" onClick={() => nav(t)}>
                  Open {t}
                </button>
              </details>
            ))}
          </>
        )}
      </section>
    </main>
  );
}
