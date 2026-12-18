import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { formatDateTime, formatMinutes } from "../../api/format";
import Button from "../../components/Button";
import DataTable from "../../components/DataTable";
import ErrorBanner from "../../components/ErrorBanner";
import Page from "../../components/Page";
import Spinner from "../../components/Spinner";
import { money, Occupancy, StatusChip, Tabs } from "./ui";
import useLoad from "./useLoad";
import "./d.css";

export default function TripsPage() {
  const navigate = useNavigate();
  const [status, setStatus] = useState("upcoming");
  const { data, error, loading } = useLoad("/company/trips", { status });
  return (
    <Page title="Trips" actions={<Button onClick={() => navigate("/company/trips/new")}>New trip</Button>}>
      <Tabs value={status} onChange={setStatus} tabs={[["upcoming", "Upcoming"], ["past", "Past"], ["cancelled", "Cancelled"]]} />
      <ErrorBanner error={error} />
      {loading ? <Spinner /> : (
        <DataTable rows={data?.items ?? []} rowKey="trip_id" onRowClick={(t) => navigate(`/company/trips/${t.trip_id}`)}
          empty={status === "upcoming" ? "No upcoming trips." : "No trips here."}
          columns={[
            { key: "trip_code", label: "Trip", render: (t) => <b>{t.trip_code}</b> },
            { key: "route_name", label: "Route", render: (t) => <>{t.route_name}<div className="muted small">{t.vehicle_model}</div></> },
            { key: "departure_time", label: "Departure", render: (t) => <>{formatDateTime(t.departure_time)}<div className="muted small">{formatMinutes(t.duration_min)}</div></> },
            { key: "trip_status", label: "Status", render: (t) => <StatusChip status={t.trip_status} /> },
            { key: "occ", label: "Seats sold", render: (t) => <Occupancy sold={t.sold_seats} total={t.total_seats} /> },
            { key: "revenue", label: "Revenue", align: "right", render: (t) => money(t.revenue) },
          ]} />
      )}
    </Page>
  );
}
