// Part C – display texts for codes returned by the API (one place, so every page says the same).

export const TRIP_TYPE_LABEL = { one_way: "One way", round_trip: "Round trip", two_leg: "Two-leg" };

export const FARE_CLASS_LABEL = { economy: "Economy", business: "Business", first: "First" };

export const PASSENGER_TYPES = [
  { value: "adult", label: "Adult" },
  { value: "child", label: "Child" },
  { value: "student", label: "Student" },
  { value: "senior", label: "Senior" },
];

// status -> [label, badge colour]
export const BOOKING_STATUS = {
  pending: ["Pending", "info"], confirmed: ["Confirmed", "success"],
  cancelled: ["Cancelled", "danger"], completed: ["Completed", "muted"],
};
export const TICKET_STATUS = {
  reserved: ["Reserved", "info"], confirmed: ["Confirmed", "success"],
  used: ["Used", "muted"], cancelled: ["Cancelled", "danger"],
};
export const WAITLIST_STATUS = {
  waiting: ["Waiting", "info"], offered: ["Offer available", "success"], booked: ["Booked", "muted"],
  expired: ["Expired", "muted"], left: ["Left", "muted"],
};

/** "Outbound" / "Return" (round trip), "Leg 1" / "Leg 2" (two-leg), "Trip" (one way) */
export function segmentLabel(tripType, segmentNo) {
  if (tripType === "round_trip") return segmentNo === 1 ? "Outbound" : "Return";
  if (tripType === "two_leg") return `Leg ${segmentNo}`;
  return "Trip";
}

export const PAYMENT_METHOD_LABEL = { credit_card: "Credit card", debit_card: "Debit card", wallet: "Wallet", points: "Loyalty points" };
