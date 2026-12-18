// <Tabs value={status} onChange={setStatus} tabs={[["pending", "Pending"], ["approved", "Approved"]]} />
export default function Tabs({ value, onChange, tabs }) {
  return (
    <div className="a-tabs" role="tablist">
      {tabs.map(([key, label]) => (
        <button key={key} type="button" role="tab" aria-selected={value === key}
          className={value === key ? "active" : ""} onClick={() => onChange(key)}>{label}</button>
      ))}
    </div>
  );
}
