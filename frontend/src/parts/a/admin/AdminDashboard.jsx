import { Link } from "react-router-dom";
import { formatTRY } from "../../../api/format";
import DataTable from "../../../components/DataTable";
import ErrorBanner from "../../../components/ErrorBanner";
import Page from "../../../components/Page";
import Spinner from "../../../components/Spinner";
import useLoad from "../useLoad";
import "../a.css";

function Stat({ value, label, warn = false, to = null }) {
  const body = (<><div className="v">{value}</div><div className="l">{label}</div></>);
  return <div className={`a-stat${warn && value > 0 ? " warn" : ""}`}>{to ? <Link to={to} style={{ color: "inherit", textDecoration: "none" }}>{body}</Link> : body}</div>;
}

export default function AdminDashboard() {
  const stats = useLoad("/admin/stats");
  const routes = useLoad("/admin/reports/popular-routes");
  const s = stats.data;

  return (
    <Page title="Administrator dashboard">
      <ErrorBanner error={stats.error || routes.error} />
      {stats.loading ? <Spinner /> : s && (
        <div className="a-stats">
          <Stat value={s.companies_pending} label="Companies waiting for approval" warn to="/admin/companies" />
          <Stat value={s.reviews_to_moderate} label="Reviews to moderate" warn to="/admin/reviews" />
          <Stat value={s.customers} label="Customers" to="/admin/users" />
          <Stat value={s.companies_approved} label="Approved companies" />
          <Stat value={s.users_suspended} label="Suspended accounts" />
          <Stat value={s.upcoming_trips} label="Upcoming trips" />
          <Stat value={s.bookings_this_month} label="Bookings this month" />
          <Stat value={formatTRY(s.revenue_this_month)} label="Revenue this month (charges − refunds)" />
        </div>
      )}
      <h2>Most popular routes</h2>
      <p className="muted small">Top 10 routes by tickets sold (view <code>v_popular_routes</code>; cancelled tickets are not counted).</p>
      {routes.loading ? <Spinner /> : (
        <DataTable rows={routes.data?.items ?? []} rowKey="route_name" empty="No tickets sold yet."
          columns={[
            { key: "route_name", label: "Route" },
            { key: "company_name", label: "Company" },
            { key: "cities", label: "From → To", render: (r) => `${r.origin_city} → ${r.destination_city}` },
            { key: "tickets_sold", label: "Tickets", align: "right" },
            { key: "bookings", label: "Bookings", align: "right" },
            { key: "revenue", label: "Revenue", align: "right", render: (r) => formatTRY(r.revenue) },
          ]} />
      )}
    </Page>
  );
}
