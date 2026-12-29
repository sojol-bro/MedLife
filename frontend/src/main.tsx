import { useState, useEffect, useRef, ReactNode } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowUpRight,
  ArrowRight,
  CalendarDays,
  X,
  Stethoscope,
  MapPin,
  Files,
  UsersRound,
  Microscope,
  Clock3,
  ChevronRight,
  CalendarCheck2,
  Search,
} from "lucide-react";
import "@fontsource-variable/inter";
import "./style.css";
import { api, Home, time, when, Visit } from "./api";
import { BookingStatus, bookingDays, dayOf, dayLabel } from "./BookingStatus";
import Desk, { tabs } from "./Desk";
import Public, { isPublic, publicPages } from "./Public";
import MegaMenu from "./MegaMenu";
import Recovery from "./Recovery";
import AdminPortal from "./AdminPortal";
import DirectoryCms from "./DirectoryCms";
const route = () =>
  location.hash.slice(2).replace("Sign-in", "Sign in") || "Home";

function Modal({
  children,
  close,
}: {
  children: ReactNode;
  close: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  return (
    <dialog ref={ref} onCancel={close}>
      <button aria-label="Close" className="close" onClick={close}>
        <X />
      </button>
      {children}
    </dialog>
  );
}
function Frame({
  children,
  full,
  close,
}: {
  children: ReactNode;
  full: boolean;
  close: () => void;
}) {
  return full ? (
    <main className="authPage">
      <div className="wrap">
        <div className="authCard">{children}</div>
      </div>
    </main>
  ) : (
    <Modal close={close}>{children}</Modal>
  );
}
function App() {
  const [home, setHome] = useState<Home>({
    user: null,
    branches: [],
    doctors: [],
    slots: [],
    bookings: [],
    csrf: "",
  });
  const [page, show] = useState(route),
    [modal, open] = useState("");
  const [error, fail] = useState(""),
    [authNotice, setAuthNotice] = useState(""),
    [offline, setOffline] = useState(false),
    [busy, setBusy] = useState(false);
  const [doctor, choose] = useState(0),
    [branch, locate] = useState(0),
    [day, pick] = useState(""),
    [slot, select] = useState(0);
  const [area, setArea] = useState(0);
  const [query, search] = useState(""),
    [intent, setIntent] = useState(""),
    [move, setMove] = useState<Visit>(),
    [patient, setPatient] = useState<number>();
  const confirmedTime = useRef("");
  const key = useRef(""),
    last = useRef("");
  const latest = useRef(0);
  async function load() {
    const seq = ++latest.current;
    try {
      const fresh = await api<Home>("home/");
      if (latest.current !== seq) return;
      const cms = await api<NonNullable<Home["cms"]>>("cms/public/").catch(() => undefined);
      setHome({ ...fresh, cms });
      setOffline(false);
    } catch {
      if (latest.current !== seq) return;
      setHome(h => ({...h, slots: [], bookings: []}));
      setOffline(true);
    }
  }
  useEffect(() => {
    load();
  }, []);
  const { user, branches, doctors, slots } = home;
  const doc = doctors.find((d) => d.id === doctor);
  const [availability, setAvailability] = useState<Home>();
  const [revision, refreshAvailability] = useState(0);
  useEffect(() => {
    if (modal !== "Book") return;
    let seq = 0;
    const pid = patient || move?.code;
    const path = user?.role === "reception" && pid ? "home/?patient=" + pid : "home/";
    async function refresh() {
      const id = ++seq;
      try {
        const fresh = await api<Home>(path);
        if (seq === id) setAvailability(fresh);
      } catch {
        if (seq === id) {
          setAvailability(undefined);
          fail("Availability unavailable. Retry to check the latest times.");
        }
      }
    }
    refresh();
    const timer = setInterval(refresh, 30000);
    window.addEventListener("focus", refresh);
    return () => { ++seq; clearInterval(timer); window.removeEventListener("focus", refresh); };
  }, [modal, patient, move?.id, user?.role, revision]);
  const list = (availability?.slots || []).filter(s => s.doctor === doctor && s.branch === branch);
  const existing = (availability?.bookings || []).filter(b => b.doctor === doctor && (!move || b.id !== move.id));
  const days = bookingDays(list, existing);
  const activeDay = days.includes(day) ? day : days[0];
  const blocked = existing.find(b => b.day === activeDay);
  const chosen = !blocked && list.find(s => s.id === slot && dayOf(s.start) === activeDay);
  const authPage = page === "Sign in" || page === "Register";
  function go(p: string) {
    location.hash = "/" + p.replace("Sign in", "Sign-in");
    show(p);
    open(p === "Sign in" || p === "Register" ? p : "");
    window.scrollTo(0, 0);
  }
  useEffect(() => {
    const sync = () => {
      const p = route();
      show(p);
      fail("");
      open(p === "Sign in" || p === "Register" ? p : "");

      window.scrollTo(0, 0);
    };
    sync();
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, []);
  useEffect(() => {
    document.title = page + " · MedLife";
    if (page === "CMS" && user?.role !== "manager" && user?.cms) { location.replace("/medlife_admin/#/CMS"); return; }
    if (!home.csrf || isPublic(page) || page === "Reset") return;
    if (authPage) {
      if (
        user &&
        !busy &&
        intent !== "Book" &&
        modal !== "Book" &&
        modal !== "Success"
      )
        go("Overview");
      return;
    }
    if (!user) {
      setIntent(page);
      go("Sign in");
    } else if (!["Overview", "Profile", ...tabs[user.role], ...(user.cms ? ["CMS"] : [])].includes(page))
      go("Overview");
  }, [page, home.user?.role, !!home.csrf]);
  function nav(target: string) {
    if (target === "CMS" && user?.role !== "manager") { location.assign("/medlife_admin/#/CMS"); return; }
    fail("");
    open("");
    if (
      !user &&
      !isPublic(target) &&
      !["Sign in", "Register", "Reset"].includes(target)
    ) {
      setIntent(target);
      go("Sign in");
      return;
    }
    if (!["Register", "Sign in"].includes(target)) setIntent("");
    go(target);
  }
  function book(id = 0, old?: Visit, pid?: number) {
    fail("");
    setAvailability(undefined);
    setMove(old);
    setPatient(pid);
    choose(id || doctors[0]?.id);
    locate(
      user?.role === "reception" ? user.branch : branch || branches[0]?.id,
    );
    pick("");
    select(0);
    open("Book");
    load();
  }
  function another(id: number) {
    book(id);
    const nextSlot = slots.find(s => s.doctor === id && !home.bookings.some(b => b.doctor === id && b.day === dayOf(s.start)));
    if (nextSlot) { locate(nextSlot.branch); pick(dayOf(nextSlot.start)); }
  }
  function start() {
    if (user && user.role !== "patient")
      nav(user.role === "reception" ? "Patients" : "Overview");
    else nav("Booking");
  }
  async function submit(data: Record<string, string>) {
    if (busy || !home.csrf) return;
    setBusy(true);
    fail("");
    try {
      if (modal === "Book") {
        if (!user) {
          setIntent("Book");
          go("Sign in");
          return;
        }
        if (!chosen) throw Error("Select an available time.");
        confirmedTime.current = chosen.start;
        const payload = {
          action: move ? "Reschedule" : "Book",
          slot: chosen.id,
          id: move?.id,
          version: move?.version,
          patient,
        };
        if (last.current !== JSON.stringify(payload)) {
          key.current = crypto.randomUUID();
          last.current = JSON.stringify(payload);
        }
        await api("change/", home.csrf, payload, key.current);
        key.current = "";
        last.current = "";
        await load();
        open("Success");
      } else {
        const result = await api<{ role?: string; detail?: string }>("auth/", home.csrf, {
          ...data,
          mode:
            modal === "Register"
              ? "register"
              : modal === "Logout"
                ? "logout"
                : "login",
        });
        if (modal === "Register" && !result.role) {
          go("Sign in");
          setAuthNotice(result.detail || "Check your email, then sign in.");
          return;
        }
        setAuthNotice("");
        await load();
        if (modal === "Logout") {
          go("Home");
          open("");
        } else if (intent === "Book" && result.role === "patient") {
          history.replaceState(null, "", "#/Booking");
          show("Booking");
          open("Book");
        } else {
          go(result.role === "patient" && intent ? intent : "Overview");
          open("");
          window.scrollTo(0, 0);
        }
        setIntent("");
      }
    } catch (e) {
      fail((e as Error).message);
      if (modal === "Book") { setAvailability(undefined); select(0); refreshAvailability(v => v + 1); }
      load();
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => {
    if (!isPublic(page) && modal !== "Book") return;
    const refresh = () => {
      if (document.visibilityState === "visible") load();
    };
    const id = setInterval(refresh, 30000);
    window.addEventListener("focus", refresh);
    return () => {
      clearInterval(id);
      window.removeEventListener("focus", refresh);
    };
  }, [page, modal]);
  function next(id: number) {
    return slots.find((s) => s.doctor === id && (!area || s.branch === area));
  }
  function homeBooking(id: number) {
    const bookings = home.bookings.filter(b => b.doctor === id);
    const first = next(id);
    return bookings.find(b => !first || b.day <= dayOf(first.start));
  }
  const pub = page === "Home";
  const actions = [
    {
      label: "Find a doctor",
      icon: Stethoscope,
      target: "Doctors",
      hint: "Search by specialty",
    },
    {
      label: "Live queue",
      icon: UsersRound,
      target: "Queue",
      hint: "Track your turn",
    },
    {
      label: "Test reports",
      icon: Files,
      target: "Reports",
      hint: "View your results",
    },
    {
      label: "Our branches",
      icon: MapPin,
      target: "Branches",
      hint: "Find a center",
    },
  ];
  return (
    <>
      <MegaMenu {...{ home, page, nav }} logout={() => open("Logout")} />
      {offline && (
        <div className="warning" role="alert">
          Cannot reach MedLife. <button onClick={load}>Retry connection</button>
        </div>
      )}
      {pub ? (
        <main>
          <section className="hero">
            <img src="/care.png" alt="A doctor listening to a patient" />
            <div className="wrap relative">
              <div className="copy">
                <div className="eyebrow">
                  <span />
                  Healthcare & diagnostics
                </div>
                <h1>{home.cms?.sections.find(s => s.section_key === "hero")?.heading || <>Better care.<br /><em>Better life.</em></>}</h1>
                <p>
                  {home.cms?.sections.find(s => s.section_key === "hero")?.body || "Find the right doctor, book a visit and access your test reports across MedLife branches in Bangladesh."}
                </p>
                <div className="flex flex-wrap gap-3">
                  <button className="btn" onClick={start}>
                    <CalendarDays size={19} />
                    Book appointment
                  </button>
                  <button className="btn light" onClick={() => nav("Doctors")}>
                    Explore doctors <ArrowRight size={18} />
                  </button>
                </div>
              </div>
              <button className="float" onClick={() => nav("Queue")}>
                <span className="icon">
                  <Clock3 />
                </span>
                <div>
                  <strong>Live queue tracking</strong>
                  <small>Know when it’s your turn</small>
                </div>
                <ChevronRight size={16} />
              </button>
            </div>
          </section>
          {!!home.cms?.announcements.length && <section className="wrap blockSpace" aria-label="Announcements">
            {home.cms.announcements.map(a => <article key={a.id} className="box"><h2>{a.title}</h2><p>{a.message}</p></article>)}
          </section>}
          <div className="wrap quick">
            {actions.map(({ icon: Icon, label, hint, target }) => (
              <button key={label} onClick={() => nav(target)}>
                <span className="icon">
                  <Icon size={24} />
                </span>
                <div>
                  <strong>{label}</strong>
                  <small>{hint}</small>
                </div>
                <ArrowUpRight size={17} />
              </button>
            ))}
          </div>
          <section className="wrap blockSpace" id="Doctors">
            <div className="eyebrow">
              <span />
              Our specialists
            </div>
            <div className="row">
              <h2>Meet our doctors</h2>
              <div className="filters">
                <select
                  aria-label="Filter by branch"
                  value={area}
                  onChange={(e) => setArea(+e.target.value)}
                >
                  <option value={0}>All branches</option>
                  {branches.map((b) => (
                    <option value={b.id} key={b.id}>
                      {b.name}
                    </option>
                  ))}
                </select>
                <label className="search">
                  <Search size={19} />
                  <input
                    placeholder="Doctor or specialty"
                    aria-label="Search doctors"
                    value={query}
                    onChange={(e) => search(e.target.value)}
                  />
                </label>
              </div>
            </div>
            <div className="cards">
              {doctors
                .filter((d) =>
                  (d.name + d.specialty)
                    .toLowerCase()
                    .includes(query.toLowerCase()),
                )
                .map((d) => (
                  <article key={d.id}>
                    <div
                      className="portrait"
                      style={{
                        backgroundPosition: d.portrait * 50 + "% center",
                      }}
                    />
                    <button onClick={() => nav("Doctor/" + d.id)}>
                      <h3>{d.name}</h3>
                    </button>
                    <p>{d.specialty}</p>
                    {homeBooking(d.id) ? <BookingStatus booking={homeBooking(d.id)!} home={home} another={() => another(d.id)} /> : <>
                    <small>
                      {next(d.id)
                        ? branches.find((b) => b.id === next(d.id)?.branch)
                            ?.name +
                          " · " +
                          when(next(d.id)!.start) +
                          " · ৳" +
                          next(d.id)?.fee
                        : "No available times"}
                    </small>
                    <button
                      className="link"
                      onClick={() =>
                        nav("Doctor/" + d.id + (area ? "/" + area : ""))
                      }
                    >
                      View availability <ArrowRight size={17} />
                    </button>
                    </>}
                  </article>
                ))}
            </div>
            {!doctors.length ? (
              <p>{offline ? "Directory unavailable" : "Loading doctors…"}</p>
            ) : (
              !doctors.some((d) =>
                (d.name + d.specialty)
                  .toLowerCase()
                  .includes(query.toLowerCase()),
              ) && <p>No matching doctors. Try a different specialty.</p>
            )}
          </section>
          <section id="Diagnostics" className="tint">
            <div className="wrap row">
              <div>
                <Microscope size={36} />
                <h2>Diagnostic services</h2>
                <p>
                  Your doctor can order tests during a consultation. Follow
                  sample collection, review and publication in your portal.
                </p>
              </div>
              <button className="btn" onClick={() => nav("Reports")}>
                View test reports <ArrowRight size={18} />
              </button>
            </div>
          </section>
          <section id="Branches" className="wrap blockSpace">
            <h2>Our branches</h2>
            <div className="cards">
              {branches.map((b) => (
                <article key={b.id}>
                  <MapPin />
                  <h3>{b.name}</h3>
                  <p>{b.address}</p>
                  <button
                    className="link"
                    onClick={() => {
                      nav("Branch/" + b.id);
                    }}
                  >
                    Appointments <ArrowRight size={16} />
                  </button>
                </article>
              ))}
            </div>
          </section>
        </main>
      ) : !home.csrf ? (
        <main className="wrap blockSpace">
          {offline ? "Connection unavailable" : "Loading MedLife…"}
        </main>
      ) : page === "Reset" ? (
        <Recovery home={home} nav={nav} />
      ) : page === "CMS" && user?.role === "manager" ? (
        <DirectoryCms csrf={home.csrf} branchName={branches.find(b => b.id === user.branch)?.name || "Branch"} />
      ) : page === "CMS" ? (
        <main className="wrap blockSpace">Opening admin portal…</main>
      ) : isPublic(page) ? (
        <Public
          key={page}
          {...{ page, home, nav }}
          reserve={(d, b, id) => {
            if (user && user.role !== "patient") {
              nav(user.role === "reception" ? "Patients" : "Overview");
              return;
            }
            book(d);
            locate(b);
            select(id || 0);
            const s = slots.find((x) => x.id === id);
            if (s) pick(dayOf(s.start));
          }}
        />
      ) : (
        !authPage &&
        user && <Desk key={user.name + page} {...{ home, page, nav, book, another }} onChanged={load} />
      )}
      <footer>
        <div className="footlinks">
          {publicPages.map((t) => (
            <button key={t} onClick={() => nav(t)}>
              {t}
            </button>
          ))}
        </div>
        MedLife · Fictional demonstration · All times in Bangladesh
      </footer>
      {modal && (
        <Frame
          full={authPage}
          close={() => {
            open("");
            fail("");
            setIntent("");
          }}
        >
          <form
            key={modal}
            onSubmit={(e) => {
              e.preventDefault();
              submit(
                Object.fromEntries(new FormData(e.currentTarget)) as Record<
                  string,
                  string
                >,
              );
            }}
          >
            {modal === "Book" ? (
              <>
                <h3>{move ? "Reschedule visit" : "Book an appointment"}</h3>
                <label>
                  Doctor
                  <select
                    disabled={!!move}
                    value={doctor}
                    onChange={(e) => {
                      choose(+e.target.value);
                      select(0);
                    }}
                  >
                    {doctors.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.name} · {d.specialty}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Branch
                  <select
                    disabled={user?.role === "reception"}
                    value={branch}
                    onChange={(e) => {
                      locate(+e.target.value);
                      select(0);
                    }}
                  >
                    {branches.map((b) => (
                      <option key={b.id} value={b.id}>
                        {b.name}
                      </option>
                    ))}
                  </select>
                </label>
                {!availability ? <p role="status">{error ? <button type="button" onClick={() => { fail(""); refreshAvailability(v => v + 1); }}>Retry availability</button> : "Loading availability..."}</p> : days.length ? (
                  <>
                    <label>
                      Visit date
                      <select
                        value={activeDay}
                        onChange={(e) => {
                          pick(e.target.value);
                          select(0);
                        }}
                      >
                        {days.map((d) => (
                          <option key={d} value={d}>{dayLabel(d)}{existing.some(b => b.day === d) ? " · Booked" : ""}</option>
                        ))}
                      </select>
                    </label>
                    {blocked ? <BookingStatus booking={blocked} home={home} another={() => {
                      const next = days.find(d => !existing.some(b => b.day === d));
                      if (next) { pick(next); select(0); }
                      else fail("No other dates available at this branch.");
                    }} /> : <>
                    <strong>Available times · Bangladesh</strong>
                    <div className="times">
                      {list
                        .filter((s) => dayOf(s.start) === activeDay)
                        .map((s) => (
                          <button
                            key={s.id}
                            type="button"
                            aria-pressed={slot === s.id}
                            onClick={() => select(s.id)}
                          >
                            {time(s.start)}
                          </button>
                        ))}
                    </div></>}
                  </>
                ) : (
                  <p>No available times. Try another branch or doctor.</p>
                )}
                {slot !== 0 && !chosen && (
                  <p role="alert">
                    This slot is no longer available. Choose a new time.
                  </p>
                )}
                {chosen && <p>Consultation fee · ৳{chosen.fee}</p>}
              </>
            ) : modal === "Success" ? (
              <>
                <CalendarCheck2 />
                <h3>Appointment confirmed</h3>
                <p>
                  {doc?.name} · {branches.find((b) => b.id === branch)?.name}
                  <br />
                  {when(confirmedTime.current)}
                </p>
                <button
                  type="button"
                  className="btn"
                  onClick={() => nav("Appointments")}
                >
                  My appointments
                </button>
              </>
            ) : modal === "Logout" ? (
              <h3>Sign out of MedLife?</h3>
            ) : (
              <>
                <h3>
                  {modal === "Register"
                    ? "Create patient account"
                    : "Sign in to MedLife"}
                </h3>
                {authNotice && <p className="saved" role="status">{authNotice}</p>}
                {modal === "Register" && (
                  <>
                    <label>
                      Full name
                      <input name="name" required />
                    </label>
                    <label>
                      Date of birth
                      <input type="date" name="dob" required />
                    </label>
                    <label>
                      Phone
                      <input name="phone" required />
                    </label>
                  </>
                )}
                <label>
                  Email
                  <input name="email" type="email" required />
                </label>
                <label>
                  Password
                  <input name="password" type="password" required />
                </label>
                <button
                  type="button"
                  className="link"
                  onClick={() => {
                    fail("");
                    go(modal === "Register" ? "Sign in" : "Register");
                  }}
                >
                  {modal === "Register"
                    ? "Already registered? Sign in"
                    : "New patient? Create an account"}
                </button>
                {modal === "Sign in" && (
                  <button
                    type="button"
                    className="link"
                    onClick={() => nav("Reset")}
                  >
                    Forgot password?
                  </button>
                )}
              </>
            )}
            {error && (
              <p role="alert" className="warning">
                {error}
              </p>
            )}
            {modal !== "Success" && !(modal === "Book" && (blocked || !availability)) && (
              <button
                className="btn"
                disabled={busy || !home.csrf || (modal === "Book" && !chosen)}
              >
                {busy
                  ? "Please wait…"
                  : modal === "Book"
                    ? user
                      ? "Confirm appointment"
                      : "Sign in to continue"
                    : modal}
              </button>
            )}
          </form>
        </Frame>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(location.pathname.startsWith("/medlife_admin/") ? <AdminPortal /> : <App />);
