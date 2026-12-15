// <Notice type="success|info|warning">Booking X7K2QA confirmed.</Notice>
export default function Notice({ type = "info", children }) {
  if (!children) return null;
  return <div className={`banner banner-${type}`}>{children}</div>;
}
