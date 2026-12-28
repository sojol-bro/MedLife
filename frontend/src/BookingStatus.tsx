import { useState } from "react";
import { CircleCheck } from "lucide-react";
import { Booking, Home, Slot, date, when } from "./api";

const calendar = new Intl.DateTimeFormat("sv-SE", {timeZone: "Asia/Dhaka"});
export const dayOf = (start: string) => calendar.format(new Date(start));
export const dayLabel = (day: string) => date(day + "T12:00:00+06:00");

export function bookingDays(slots: Slot[], bookings: Booking[]) {
  return [...new Set([...slots.map(s => dayOf(s.start)), ...bookings.map(b => b.day)])].sort();
}

export function BookedBadge() {
  return <span className="bookedBadge"><CircleCheck size={16} />Booked</span>;
}

export function BookingStatus({booking, home, another}: {
  booking: Booking; home: Home; another: () => void;
}) {
  const [expanded, expand] = useState(false);
  const branch = home.branches.find(b => b.id === booking.branch);
  return <div className="bookingStatus">
    <BookedBadge />
    <small>{booking.start ? when(booking.start) : dayLabel(booking.day)} {branch && " · " + branch.name}</small>
    {booking.id && <button type="button" className="link" aria-expanded={expanded}
      onClick={() => expand(!expanded)}>View Appointment</button>}
    {expanded && booking.id && <p>Appointment #{booking.id} · {home.doctors.find(d => d.id === booking.doctor)?.name} · {booking.state}</p>}
    <button type="button" className="link" onClick={another}>Choose Another Date</button>
  </div>;
}
