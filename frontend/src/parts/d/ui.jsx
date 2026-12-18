// Small helpers shared by the Part D pages.
import { formatTRY } from "../../api/format";

export const CLASS_LABEL = { economy: "Economy", business: "Business", first: "First" };
export const TYPE_LABEL = { bus: "Bus", train: "Train", aircraft: "Aircraft" };
export const STATUS_LABEL = { scheduled: "Scheduled", delayed: "Delayed", cancelled: "Cancelled", completed: "Completed" };

export function Tabs({ value, onChange, tabs }) {
  return (
    <div className="d-tabs" role="tablist">
      {tabs.map(([key, label]) => (
        <button key={key} type="button" role="tab" aria-selected={value === key}
          className={value === key ? "active" : ""} onClick={() => onChange(key)}>{label}</button>
      ))}
    </div>
  );
}

export function Occupancy({ sold, total }) {
  const pct = total ? Math.round((100 * sold) / total) : 0;
  return (
    <div className="d-occ" title={`${sold} of ${total} seats sold`}>
      <div className="d-occ-bar"><span style={{ width: `${pct}%` }} /></div>
      <span className="small">{sold}/{total}</span>
    </div>
  );
}

export const StatusChip = ({ status }) => <span className={`d-chip ${status}`}>{STATUS_LABEL[status] ?? status}</span>;

export function Stat({ value, label }) {
  return <div className="d-stat"><div className="v">{value}</div><div className="l">{label}</div></div>;
}

export const money = (n) => formatTRY(n);

/** "2026-12-30T09:00:00" -> "2026-12-30T09:00" (value of <input type="datetime-local">) */
export const toLocalInput = (iso) => (iso ? String(iso).slice(0, 16) : "");
