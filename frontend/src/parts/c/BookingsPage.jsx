// Part C – /bookings "My reservations" (wireframe reservations.png): tabs Active / Past, row -> detail.
import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import Button from "../../components/Button";
import DataTable from "../../components/DataTable";
import ErrorBanner from "../../components/ErrorBanner";
import Notice from "../../components/Notice";
import Page from "../../components/Page";
import Spinner from "../../components/Spinner";
import { formatDateTime, formatTRY } from "../../api/format";
import { cApi } from "./api";
import CancelDialog from "./CancelDialog";
import { BOOKING_STATUS, TRIP_TYPE_LABEL } from "./labels";
import { StatusBadge, Tabs } from "./ui";
import { useLoad } from "./useLoad";

const PERIODS = [{ value: "active", label: "Active" }, { value: "past", label: "Past" }];

export default function BookingsPage() {
  const [params, setParams] = useSearchParams();
  const period = params.get("period") === "past" ? "past" : "active";
  const navigate = useNavigate();
  const { data, error, loading, reload } = useLoad(() => cApi.bookings(period), [period]);
  const [cancelling, setCancelling] = useState(null);       // booking row in the dialog
  const [notice, setNotice] = useState(null);

  const columns = [
    { key: "pnr_code", label: "Booking" },
    { key: "trip_type", label: "Type", render: (r) => TRIP_TYPE_LABEL[r.trip_type] ?? r.trip_type },
    { key: "first_departure", label: "First departure", render: (r) => formatDateTime(r.first_departure) },
    { key: "active_tickets", label: "Tickets", align: "right" },
    { key: "total_price", label: "Total", align: "right", render: (r) => formatTRY(r.total_price) },
    { key: "booking_status", label: "Status", render: (r) => <StatusBadge map={BOOKING_STATUS} value={r.booking_status} /> },
    {
      key: "actions", label: "", align: "right",
      render: (r) => (
        <span className="page-actions" style={{ justifyContent: "flex-end" }} onClick={(e) => e.stopPropagation()}>
          <Button variant="secondary" onClick={() => navigate(`/bookings/${r.booking_id}`)}>Details</Button>
          {period === "active" && r.active_tickets > 0 && (
            <Button variant="danger" onClick={() => setCancelling(r)}>Cancel</Button>
          )}
        </span>
      ),
    },
  ];

  return (
    <Page title="My reservations">
      <Tabs tabs={PERIODS} value={period} onChange={(p) => { setNotice(null); setParams({ period: p }); }} />
      <Notice type="success">{notice}</Notice>
      <ErrorBanner error={error} />
      {loading && !data ? <Spinner /> : data && (
        <DataTable columns={columns} rows={data.items} rowKey="booking_id"
          empty={period === "active" ? "You have no upcoming reservations." : "No past or cancelled reservations."}
          onRowClick={(r) => navigate(`/bookings/${r.booking_id}`)} />
      )}
      <CancelDialog booking={cancelling} open={!!cancelling} onClose={() => setCancelling(null)}
        onCancelled={(res) => {
          setNotice(`Booking ${cancelling.pnr_code} cancelled. Refund of ${formatTRY(res.refund_total)} issued.`);
          setCancelling(null);
          reload();
        }} />
    </Page>
  );
}
