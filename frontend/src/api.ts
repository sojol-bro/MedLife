export type User = {
  admin?: boolean;
  cms?: boolean;
  name: string;
  role: string;
  branch: number;
};
export type Branch = { name: string; address: string; id: number };
export type Doctor = {
  id: number;
  name: string;
  specialty: string;
  portrait: number;
};
export type Slot = {
  id: number;
  start: string;
  doctor: number;
  branch: number;
  fee: number;
};
export type Booking = {
  doctor: number;
  day: string;
  id?: number;
  branch?: number;
  start?: string;
  state?: string;
};
export type Home = {
  cms?: {
    pages: { id: number; slug: string; title: string; status: string }[];
    sections: { page: number; section_key: string; heading: string; body: string; is_published: boolean }[];
    faqs: { id: number; question: string; answer: string; category?: string }[];
    announcements: { id: number; title: string; message: string }[];
    menu: { id: number; label: string; href: string; parent: number | null; sort_order: number }[];
  };
  bookings: Booking[];
  user: User | null;
  branches: Branch[];
  doctors: Doctor[];
  slots: Slot[];
  csrf: string;
};
export type Visit = {
  id: number;
  patient: string;
  code: number;
  version: number;
  doctor: string;
  doctor_id: number;
  branch: string;
  state: string;
  serial: number | null;
  now: number | null;
  ahead: number | null;
  start: string;
  paid: number;
  fee: number;
  entries?: { kind: string; amount: number; date: string }[];
  reports: { test: string; state: string; result: string; id: number }[];
};
export type Data = {
  staff?: { first_name: string; role: string; is_active: boolean }[];
  visits: Visit[];
  sessions: { doctor: string; branch: string; id: number; start: string }[];
  notices: { message: string; created: string }[];
  audit: {
    actor__first_name: string;
    action: string;
    target: string;
    created: string;
    reason: string;
  }[];
};
export const date = (d: string) =>
  new Date(d).toLocaleDateString("en-GB", {
    timeZone: "Asia/Dhaka",
    weekday: "short",
    month: "short",
    day: "numeric",
  });
export const time = (d: string) =>
  new Date(d).toLocaleTimeString("en-US", {
    timeZone: "Asia/Dhaka",
    hour: "numeric",
    minute: "2-digit",
  });
export const when = (d: string) => date(d) + " · " + time(d);
export async function api<T>(
  url: string,
  csrf = "",
  body?: object,
  key = "",
): Promise<T> {
  const res = await fetch("/api/" + url, {
    method: body ? "POST" : "GET",
    headers: {
      "Content-Type": "application/json",
      "X-CSRFToken": csrf,
      "Idempotency-Key": key,
    },
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => null);
  if (!res.ok || !data)
    throw Error(
      data?.detail || "Connection interrupted. Reload and check your session.",
    );
  return data;
}
