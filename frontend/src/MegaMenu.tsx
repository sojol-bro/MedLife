import { useEffect, useRef, useState } from "react";
import {
  ArrowUpRight,
  ChevronDown,
  ChevronRight,
  HeartPulse,
  Menu,
  X,
  UserRound,
  LogOut,
  CalendarDays,
  Stethoscope,
  MapPin,
  Files,
  FlaskConical,
  Activity,
  Building2,
  Headphones,
  Clock,
  LucideIcon,
} from "lucide-react";
import type { Home } from "./api";
import { tabs } from "./Desk";
import { tests } from "./Public";
import "./menu.css";

type Item = [string, string, LucideIcon?, string?];
type Column = [string, Item[]];
type Group = { name: string; columns: Column[]; feature: Item };
type Props = {
  home: Home;
  page: string;
  nav: (p: string) => void;
  logout: () => void;
};

function groups({ user, doctors, branches, cms }: Home): Group[] {
  const directory: Item[] = [
    ["Doctors", "Find a doctor", Stethoscope, "View fees and open times"],
    ["Departments", "Medical departments", HeartPulse, "Explore specialties"],
    ["Branches", "All branches", MapPin, "Choose your center"],
  ];
  const centers: Item[] = branches.map((b) => [
    "Branch/" + b.id,
    b.name,
    MapPin,
    b.address,
  ]);
  const contacts: Item[] = [
    ["About", "About MedLife", Building2],
    ["Contact", "Contact & FAQs", Headphones],
  ];
  const contentLinks: Item[] = (cms?.menu || []).filter(item => item.parent === null).map(item => [item.href.startsWith("/#/") ? item.href.slice(3) : item.href, item.label]);
  const specialists: Item[] = doctors.map((d) => [
    "Doctor/" + d.id,
    d.name,
    UserRound,
    d.specialty,
  ]);
  const staff = user && user.role !== "patient";
  const workspace: Item[] = user
    ? [...tabs[user.role].map((t): Item => [t, t]), ...(user.cms && user.role !== "manager" ? [["CMS", "Content management"] as Item] : [])]
    : [
        ["Appointments", "My appointments"],
        ["Queue", "Live queue"],
        ["Reports", "Test reports"],
        ["Bills", "Bills & payments"],
      ];
  const visit: Item = staff
    ? ["Overview", "Open workspace", Activity, "View today’s activity"]
    : [
        "Booking",
        "Book an appointment",
        CalendarDays,
        "Choose a doctor and time",
      ];
  const base: Group[] = [
    {
      name: "Find care",
      columns: [
        ["Care directory", directory],
        ["Specialists", specialists],
        [
          "Departments",
          [...new Set(doctors.map((d) => d.specialty))].map((s) => [
            "Departments/" + encodeURIComponent(s),
            s,
          ]),
        ],
      ],
      feature: visit,
    },
    {
      name: "Diagnostics",
      columns: [
        [
          "Laboratory",
          [
            [
              "Diagnostics",
              "All diagnostic tests",
              FlaskConical,
              "Search by test or sample",
            ],
            ["Contact", "Test support", Headphones, "Ask your branch"],
          ],
        ],
        [
          "Blood tests",
          tests
            .filter((t) => t[1] === "Blood")
            .slice(0, 3)
            .map((t) => ["Diagnostics/" + t[2], t[0]]),
        ],
        [
          "More tests",
          tests
            .filter(
              (t) =>
                !tests
                  .filter((x) => x[1] === "Blood")
                  .slice(0, 3)
                  .includes(t),
            )
            .map((t) => ["Diagnostics/" + t[2], t[0]]),
        ],
      ],
      feature:
        staff && !tabs[user.role].includes("Reports")
          ? visit
          : [
              "Reports",
              "Test reports",
              Files,
              "Track progress and see available results",
            ],
    },
    {
      name: "Branches",
      columns: [
        ["Visit a branch", centers],
        ["Plan your visit", [directory[0], directory[1], visit]],
        ["Information", [...contacts, ...contentLinks]],
      ],
      feature: [
        "Branches",
        "Explore all branches",
        MapPin,
        "Compare locations and doctors",
      ],
    },
    {
      name: staff ? "Workspace" : "Patient services",
      columns: [
        ["Quick access", workspace.slice(0, 4)],
        [
          "More services",
          staff
            ? [...workspace.slice(4), ["Profile", "My profile", UserRound]]
            : [
                visit,
                ["Notifications", "Notifications", Clock],
                ["Profile", "My profile", UserRound],
              ],
        ],
        [
          "Help & support",
          [
            ...contacts,
            ...(!user
              ? [["Register", "Create account", UserRound] as Item]
              : []),
          ],
        ],
      ],
      feature: user
        ? ["Overview", "My dashboard", Activity, "See your latest updates"]
        : [
            "Sign in",
            "Sign in to MedLife",
            UserRound,
            "Access your private records",
          ],
    },
  ];
  const topLevel = (cms?.menu || []).filter(item => item.parent === null);
  if (topLevel.length) {
    base.push({
      name: "More",
      columns: topLevel.map(parent => [parent.label,
        (cms?.menu || []).filter(item => item.parent === parent.id).map(item => [item.href.startsWith("/#/") ? item.href.slice(3) : item.href, item.label] as Item)
      ]),
      feature: contentLinks[0],
    });
  }
  return base;
}

export default function MegaMenu({ home, page, nav, logout }: Props) {
  const [active, set] = useState(""),
    [mobile, expand] = useState(false);
  const root = useRef<HTMLElement>(null),
    toggle = useRef<HTMLButtonElement>(null),
    timer = useRef<number>(0);
  const items = groups(home);
  function stop() {
    window.clearTimeout(timer.current);
  }
  function close() {
    stop();
    set("");
    expand(false);
  }
  function follow(p: string) {
    close();
    if (p.startsWith("https://")) { window.location.assign(p); return; }
    nav(p);
  }
  useEffect(() => {
    close();
  }, [page, home.user?.role]);
  useEffect(() => {
    function outside(e: PointerEvent) {
      if (!root.current?.contains(e.target as Node)) close();
    }
    function escape(e: KeyboardEvent) {
      if (e.key !== "Escape") return;
      if (active) {
        root.current
          ?.querySelector<HTMLButtonElement>(".trigger[aria-expanded=true]")
          ?.focus();
        set("");
      } else if (mobile) {
        close();
        toggle.current?.focus();
      }
    }
    const mq = matchMedia("(max-width: 1040px)");
    mq.addEventListener("change", close);
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", escape);
    return () => {
      stop();
      mq.removeEventListener("change", close);
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("keydown", escape);
    };
  }, [active, mobile]);
  function link([to, label, Icon, desc]: Item, feature = false) {
    return (
      <a
        key={to}
        className={feature ? "featureMenu" : "destination"}
        href={"#/" + to.replace("Sign in", "Sign-in")}
        onClick={(e) => {
          if (e.metaKey || e.ctrlKey || e.shiftKey) return;
          e.preventDefault();
          follow(to);
        }}
      >
        {Icon && (
          <span className="menuIcon">
            <Icon size={20} />
          </span>
        )}
        <span>
          {label}
          {desc && <small>{desc}</small>}
        </span>
        {feature ? <ArrowUpRight /> : <ChevronRight size={15} />}
      </a>
    );
  }
  return (
    <header
      className="siteHead"
      ref={root}
      onBlur={(e) => {
        if (e.relatedTarget && !e.currentTarget.contains(e.relatedTarget))
          close();
      }}
      onMouseLeave={() => {
        if (!mobile && !root.current?.querySelector(".megaPanel :focus")) {
          stop();
          timer.current = window.setTimeout(() => set(""), 220);
        }
      }}
      onMouseEnter={stop}
    >
      <div className="wrap flex items-center justify-between">
        <button className="brand" onClick={() => follow("Home")}>
          <HeartPulse size={36} strokeWidth={2.4} />
          <b>
            Med<span>Life</span>
          </b>
        </button>
        <nav
          id="primary"
          aria-label="Main"
          className={mobile ? "expanded" : ""}
        >
          <button
            className="homeLink"
            onMouseEnter={() => set("")}
            onClick={() => follow("Home")}
          >
            Home
          </button>
          {items.map(({ name, columns, feature }, i) => {
            const opened = active === name;
            return (
              <div key={name} className="menuGroup">
                <button
                  className="trigger"
                  id={"nav-" + i}
                  aria-expanded={opened}
                  aria-controls={"panel-" + i}
                  onPointerEnter={(e) => {
                    if (e.pointerType === "mouse" && !mobile) {
                      stop();
                      timer.current = window.setTimeout(() => set(name), 150);
                    }
                  }}
                  onClick={() => {
                    stop();
                    set(opened ? "" : name);
                  }}
                  onKeyDown={(e) => {
                    if (e.key === "ArrowDown") {
                      e.preventDefault();
                      stop();
                      set(name);
                      requestAnimationFrame(() =>
                        document
                          .querySelector<HTMLAnchorElement>(
                            "#panel-" + i + " a",
                          )
                          ?.focus(),
                      );
                    }
                  }}
                >
                  {name}
                  <ChevronDown size={15} />
                </button>
                <section
                  className="megaPanel"
                  hidden={!opened}
                  id={"panel-" + i}
                  aria-labelledby={"nav-" + i}
                  onMouseEnter={stop}
                >
                  {opened && (
                    <div className="wrap megaGrid">
                      {columns.map(([label, links]) => (
                        <div key={label}>
                          <h4>{label}</h4>
                          {links.map((item) => link(item))}
                        </div>
                      ))}
                      {link(feature, true)}
                    </div>
                  )}
                </section>
              </div>
            );
          })}
          {!home.user && (
            <button
              className="btn mobileBook"
              onClick={() => follow("Booking")}
            >
              Book appointment
            </button>
          )}
        </nav>
        <div className="accountLinks">
          <button className="login" onClick={() => follow("Overview")}>
            <UserRound size={18} />
            {home.user ? "My portal" : "Sign in"}
          </button>
          {home.user ? (
            <button
              aria-label="Sign out"
              onClick={() => {
                close();
                logout();
              }}
            >
              <LogOut size={19} />
            </button>
          ) : (
            <button className="btn top" onClick={() => follow("Booking")}>
              Book appointment <ArrowUpRight size={16} />
            </button>
          )}
          <button
            ref={toggle}
            aria-expanded={mobile}
            aria-controls="primary"
            aria-label="Menu"
            className="mobile"
            onClick={() => {
              set("");
              expand(!mobile);
            }}
          >
            {mobile ? <X /> : <Menu />}
          </button>
        </div>
      </div>
    </header>
  );
}
