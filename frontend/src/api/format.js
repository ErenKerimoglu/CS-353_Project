// Display helpers (Part A) – use these everywhere so the UI looks the same.

const tryFmt = new Intl.NumberFormat("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const dtFmt = new Intl.DateTimeFormat("en-GB", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", hour12: false });
const dFmt = new Intl.DateTimeFormat("en-GB", { day: "2-digit", month: "short", year: "numeric" });
const tFmt = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", hour12: false });

/** 1234.5 -> "1.234,50 TRY" */
export const formatTRY = (n) => (n === null || n === undefined ? "–" : `${tryFmt.format(Number(n))} TRY`);

/** "2026-12-21T08:00:00" -> "21 Dec 2026, 08:00" */
export const formatDateTime = (s) => (s ? dtFmt.format(new Date(s)) : "–");

/** "2026-12-21" -> "21 Dec 2026" */
export const formatDate = (s) => (s ? dFmt.format(new Date(s)) : "–");

/** "2026-12-21T08:00:00" -> "08:00" */
export const formatTime = (s) => (s ? tFmt.format(new Date(s)) : "–");

/** 330 -> "5 h 30 min" */
export const formatMinutes = (m) => {
  if (m === null || m === undefined) return "–";
  const h = Math.floor(m / 60);
  const min = Math.round(m % 60);
  return h ? (min ? `${h} h ${min} min` : `${h} h`) : `${min} min`;
};

/** Date -> "2026-12-21" (value for <input type="date"> and API params) */
export const toISODate = (d) => {
  const x = new Date(d);
  return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}-${String(x.getDate()).padStart(2, "0")}`;
};
