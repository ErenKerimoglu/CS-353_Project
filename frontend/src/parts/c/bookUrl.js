// Part C – the /book URL contract (00_CONTRACT §5.1), parsed and built in one place.
//
//   /book?type=one_way&trips=3&class=economy&passengers=2
//   /book?type=round_trip&trips=1,2&class=economy,business        (one class per trip, or one for all)
//   /book?type=two_leg&trips=3,4&class=economy&waitlist_entry=7
import { FARE_CLASS_LABEL } from "./labels.js";

const SEGMENTS = { one_way: 1, round_trip: 2, two_leg: 2 };
export const MAX_PASSENGERS = 9;

/** URLSearchParams -> {type, tripIds, classes, passengers, waitlistEntry} or {error} */
export function parseBookParams(params) {
  const type = params.get("type") || "one_way";
  if (!SEGMENTS[type]) return { error: `Unknown booking type "${type}".` };
  const tripIds = (params.get("trips") || "").split(",").filter(Boolean).map(Number);
  if (tripIds.length !== SEGMENTS[type] || tripIds.some((n) => !Number.isInteger(n) || n < 1)) {
    return { error: "The link does not name the right trips. Please start again from the search." };
  }
  let classes = (params.get("class") || "economy").split(",").filter(Boolean);
  if (classes.length === 1) classes = tripIds.map(() => classes[0]);
  if (classes.length !== tripIds.length || classes.some((c) => !FARE_CLASS_LABEL[c])) {
    return { error: "The link names an unknown fare class." };
  }
  const passengers = Number(params.get("passengers") || 1);
  if (!Number.isInteger(passengers) || passengers < 1 || passengers > MAX_PASSENGERS) {
    return { error: `The number of passengers must be 1–${MAX_PASSENGERS}.` };
  }
  const we = params.get("waitlist_entry");
  const waitlistEntry = we ? Number(we) : null;
  if (we && (!Number.isInteger(waitlistEntry) || waitlistEntry < 1)) return { error: "Invalid waiting-list offer." };
  return { type, tripIds, classes, passengers, waitlistEntry };
}

/** inverse of parseBookParams */
export function buildBookUrl({ type, tripIds, classes, passengers = 1, waitlistEntry = null }) {
  const p = new URLSearchParams({ type, trips: tripIds.join(","), class: classes.join(","), passengers: String(passengers) });
  if (waitlistEntry) p.set("waitlist_entry", String(waitlistEntry));
  return `/book?${p.toString().replace(/%2C/g, ",")}`;
}
