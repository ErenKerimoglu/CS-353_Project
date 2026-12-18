import { useNavigate } from "react-router-dom";
import { formatDateTime } from "../../api/format";
import { useAuth } from "../../auth/AuthContext";
import Button from "../../components/Button";
import DataTable from "../../components/DataTable";
import ErrorBanner from "../../components/ErrorBanner";
import Page from "../../components/Page";
import Spinner from "../../components/Spinner";
import { money, Occupancy, Stat, StatusChip } from "./ui";
import useLoad from "./useLoad";
import "./d.css";

export default function CompanyDashboard() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const { data: d, error, loading } = useLoad("/company/dashboard");

  return (
    <Page title={user.display_name} actions={<Button onClick={() => navigate("/company/trips/new")}>New trip</Button>}>
      <ErrorBanner error={error} />
      {loading ? <Spinner /> : d && (
        <>
          <div className="d-stats">
            <Stat value={d.upcoming_trips} label="Upcoming trips" />
            <Stat value={d.tickets_sold_30d} label="Tickets sold (last 30 days)" />
            <Stat value={money(d.revenue_30d)} label="Ticket revenue (last 30 days)" />
            <Stat value={d.occupancy_pct === null ? "–" : `${d.occupancy_pct} %`} label="Occupancy of upcoming trips" />
            <Stat value={d.avg_rating === null ? "–" : `${d.avg_rating} ★`} label="Average rating" />
            <Stat value={`${d.routes} / ${d.vehicles}`} label="Routes / vehicles" />
          </div>
          <h2>Next trips</h2>
          <DataTable rows={d.next_trips} rowKey="trip_id" onRowClick={(t) => navigate(`/company/trips/${t.trip_id}`)}
            empty="No upcoming trips. Create a route, a vehicle and a cancellation policy, then add a trip."
            columns={[
              { key: "trip_code", label: "Trip", render: (t) => <b>{t.trip_code}</b> },
              { key: "route_name", label: "Route" },
              { key: "departure_time", label: "Departure", render: (t) => formatDateTime(t.departure_time) },
              { key: "trip_status", label: "Status", render: (t) => <StatusChip status={t.trip_status} /> },
              { key: "occ", label: "Seats sold", render: (t) => <Occupancy sold={t.sold_seats} total={t.total_seats} /> },
              { key: "revenue", label: "Revenue", align: "right", render: (t) => money(t.revenue) },
            ]} />
        </>
      )}
    </Page>
  );
}
