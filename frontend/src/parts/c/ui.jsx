// Part C – small UI pieces shared by the booking pages (styles in c.css, prefixed "c-").
//
//   <StatusBadge map={BOOKING_STATUS} value="confirmed" />
//   <Tabs tabs={[{value: "active", label: "Active"}, ...]} value={period} onChange={setPeriod} />
import "./c.css";

export function StatusBadge({ map, value }) {
  const [label, tone] = map[value] ?? [value, "muted"];
  return <span className={`c-badge c-badge-${tone}`}>{label}</span>;
}

export function Tabs({ tabs, value, onChange }) {
  return (
    <div className="c-tabs" role="tablist">
      {tabs.map((t) => (
        <button key={t.value} type="button" role="tab" aria-selected={t.value === value}
          className={`c-tab${t.value === value ? " active" : ""}`} onClick={() => onChange(t.value)}>
          {t.label}
        </button>
      ))}
    </div>
  );
}

/** shown when trip data comes from fixtures.js (Part B not merged yet) */
export function FixtureNote({ show }) {
  if (!show) return null;
  return <p className="muted small">Trip details are sample data until the trip pages (Part B) are available.</p>;
}
