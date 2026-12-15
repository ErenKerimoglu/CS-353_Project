// <Spinner />  or  <Spinner label="Searching trips…" />
export default function Spinner({ label = "Loading…" }) {
  return (
    <div className="spinner-wrap">
      <span className="spinner" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}
