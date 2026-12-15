// Part C – pure logic of the /book form: form state, field checks, seat selection and the API body.
// No React here, so it can be checked with plain Node. The server validates everything again
// (backend/app/services/c_booking_rules.py); these checks only give early messages at the fields.

export const NAME_MAX = 60;

export function newPassenger(segmentNos, prefill = {}) {
  return {
    first_name: prefill.first_name ?? "", last_name: prefill.last_name ?? "",
    birth_date: prefill.birth_date ?? "", passenger_type: prefill.passenger_type ?? "adult",
    seats: Object.fromEntries(segmentNos.map((n) => [n, null])),
  };
}

/** "Jane Doe" -> {first_name: "Jane", last_name: "Doe"} (pre-fill of passenger 1) */
export function splitName(displayName = "") {
  const parts = displayName.trim().split(/\s+/).filter(Boolean);
  if (parts.length < 2) return { first_name: parts[0] ?? "", last_name: "" };
  return { first_name: parts.slice(0, -1).join(" "), last_name: parts[parts.length - 1] };
}

const todayISO = () => new Date().toISOString().slice(0, 10);

/** -> [{field: message}] one object per passenger (empty object = ok) */
export function passengerErrors(passengers, today = todayISO()) {
  return passengers.map((p) => {
    const e = {};
    for (const f of ["first_name", "last_name"]) {
      if (!p[f].trim()) e[f] = "Required";
      else if (p[f].trim().length > NAME_MAX) e[f] = `At most ${NAME_MAX} characters`;
    }
    if (!/^\d{4}-\d{2}-\d{2}$/.test(p.birth_date)) e.birth_date = "Required";
    else if (p.birth_date >= today) e.birth_date = "Must be in the past";
    return e;
  });
}

export const hasErrors = (errs) => (Array.isArray(errs) ? errs.some(hasErrors) : Object.keys(errs).length > 0);

export function luhnOk(number) {
  if (!/^\d+$/.test(number)) return false;
  let sum = 0;
  [...number].reverse().forEach((ch, i) => {
    let d = Number(ch);
    if (i % 2 === 1) { d *= 2; if (d > 9) d -= 9; }
    sum += d;
  });
  return sum % 10 === 0;
}

/** card form -> {field: message} */
export function cardErrors(card, now = new Date()) {
  const e = {};
  if (!card.card_holder.trim()) e.card_holder = "Required";
  const number = card.card_number.replace(/[\s-]/g, "");
  if (number.length !== 16 || !luhnOk(number)) e.card_number = "Enter a valid 16-digit card number";
  const m = card.expiry.trim().match(/^(\d{2})\/(\d{2})$/);
  if (!m || Number(m[1]) < 1 || Number(m[1]) > 12) e.expiry = "Use MM/YY";
  else {
    const year = 2000 + Number(m[2]);
    const month = Number(m[1]);
    if (year < now.getFullYear() || (year === now.getFullYear() && month < now.getMonth() + 1)) e.expiry = "Card has expired";
  }
  if (!/^\d{3}$/.test(card.cvc.trim())) e.cvc = "3 digits";
  return e;
}

/** click on a seat of a segment for the active passenger:
 *  own seat -> back to automatic, seat of another passenger -> unchanged, free seat -> chosen */
export function toggleSeat(passengers, segmentNo, passengerIndex, seatNo) {
  const current = passengers[passengerIndex].seats[segmentNo];
  if (current !== seatNo && passengers.some((p, i) => i !== passengerIndex && p.seats[segmentNo] === seatNo)) {
    return passengers;
  }
  return passengers.map((p, i) => (i !== passengerIndex ? p
    : { ...p, seats: { ...p.seats, [segmentNo]: current === seatNo ? null : seatNo } }));
}

/** forget one seat everywhere (after SEAT_TAKEN) */
export const releaseSeat = (passengers, segmentNo, seatNo) =>
  passengers.map((p) => (p.seats[segmentNo] === seatNo ? { ...p, seats: { ...p.seats, [segmentNo]: null } } : p));

/** booking (from the URL) + form state -> body of POST /api/bookings (or /quote with withPayment = false) */
export function buildBody(booking, form, withPayment = true) {
  const body = {
    trip_type: booking.type,
    segments: booking.tripIds.map((trip_id, i) => ({ segment_no: i + 1, trip_id, fare_class: booking.classes[i] })),
    passengers: form.passengers.map((p) => ({
      first_name: p.first_name.trim(), last_name: p.last_name.trim(), birth_date: p.birth_date,
      passenger_type: p.passenger_type, seats: { ...p.seats },
    })),
    discount_code: form.appliedCode || null,
    waitlist_entry_id: booking.waitlistEntry || null,
  };
  if (withPayment) {
    const payment = {};
    if (form.payCard) {
      Object.assign(payment, { method: form.card.method, card_holder: form.card.card_holder.trim(),
        card_number: form.card.card_number.replace(/[\s-]/g, ""), expiry: form.card.expiry.trim(),
        cvc: form.card.cvc.trim() });
    }
    if (form.redeem) payment.redeem = { membership_no: form.redeem.membership_no, points: form.redeem.points };
    body.payment = payment;
  }
  return body;
}

/** amount left for the card after loyalty points */
export const amountToPay = (total, redeem) => Math.max(0, Math.round(((total ?? 0) - (redeem?.value ?? 0)) * 100) / 100);

/** body of POST /api/bookings/quote: the price only depends on the trips, classes, passenger count and code,
 *  so placeholder passengers are sent and the summary works before any name is typed */
export function buildQuoteBody(booking, passengerCount, code) {
  const segmentNos = booking.tripIds.map((_, i) => i + 1);
  return buildBody(booking, {
    passengers: Array.from({ length: passengerCount }, (_, i) =>
      newPassenger(segmentNos, { first_name: "Passenger", last_name: String(i + 1), birth_date: "2000-01-01" })),
    appliedCode: code,
  }, false);
}
