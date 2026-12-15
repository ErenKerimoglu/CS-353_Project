// Small helpers shared by the loyalty pages.

const pointsFmt = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 0 });

/** 1170 -> "1.170" (same grouping as formatTRY) */
export const formatPoints = (n) => (n === null || n === undefined ? "–" : pointsFmt.format(Number(n)));

/** 1.2 -> "1.2×" */
export const formatMultiplier = (m) => `${Number(m).toLocaleString("en-US", { maximumFractionDigits: 2 })}×`;

/** Share of the way from the current tier to the next one, 0–100 (100 when the top tier is reached). */
export function tierProgress(m) {
  if (!m.next_tier) return 100;
  const span = m.next_tier_min_points - m.tier_min_points;
  if (span <= 0) return 0;
  return Math.max(0, Math.min(100, ((m.lifetime_points - m.tier_min_points) / span) * 100));
}
