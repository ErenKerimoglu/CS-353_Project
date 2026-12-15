export const TRANSPORT_LABELS = { bus: "Bus", train: "Train", aircraft: "Flight" };
export const PASSENGER_OPTIONS = [1, 2, 3, 4, 5, 6, 7, 8, 9];

/** Days between two ISO date-times as calendar days, e.g. an overnight bus -> 1 */
export const dayDifference = (from, to) =>
  Math.round((Date.parse(to.slice(0, 10)) - Date.parse(from.slice(0, 10))) / 86400000);

/** Address of Part C's booking page (contract §5.1). `type`: one_way | round_trip | two_leg */
export const bookPath = ({ type, trips, classes, passengers }) =>
  `/book?type=${type}&trips=${trips.join(",")}&class=${classes.join(",")}&passengers=${passengers}`;

/** Guests log in first and then continue on the same booking page. */
export const bookLinkFor = (user, booking) =>
  user ? bookPath(booking) : `/login?next=${encodeURIComponent(bookPath(booking))}`;

/** Companies and administrators can look at trips but not book them. */
export const mayBook = (user) => !user || user.role === "customer";
