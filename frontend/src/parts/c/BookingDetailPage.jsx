// Part C – /bookings/:id: one reservation with tickets grouped by segment, payments, cancellations,
// "Cancel reservation" and "Rate this trip" (-> Part B's /reviews/new?trip_id=). ?new=1 shows the
// confirmation banner after booking.
import { useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import Button from "../../components/Button";
import DataTable from "../../components/DataTable";
import ErrorBanner from "../../components/ErrorBanner";
import Notice from "../../components/Notice";
import Page from "../../components/Page";
import Spinner from "../../components/Spinner";
import { formatDateTime, formatTRY } from "../../api/format";
import { cApi } from "./api";
import CancelDialog from "./CancelDialog";
import {
  BOOKING_STATUS, FARE_CLASS_LABEL, PAYMENT_METHOD_LABEL, TICKET_STATUS, TRIP_TYPE_LABEL, segmentLabel,
} from "./labels";
import { StatusBadge } from "./ui";
import { useLoad } from "./useLoad";

const ticketColumns = [
  { key: "ticket_no", label: "Ticket" },
  { key: "passenger", label: "Passenger" },
  { key: "passenger_type", label: "Type", render: (t) => t.passenger_type[0].toUpperCase() + t.passenger_type.slice(1) },
  { key: "fare_class", label: "Class", render: (t) => FARE_CLASS_LABEL[t.fare_class] ?? t.fare_class },
  { key: "seat_no", label: "Seat", render: (t) => t.seat_no ?? "–" },
  { key: "price_paid", label: "Paid", align: "right", render: (t) => formatTRY(t.price_paid) },
  { key: "ticket_status", label: "Status", render: (t) => <StatusBadge map={TICKET_STATUS} value={t.ticket_status} /> },
];

const paymentColumns = [
  { key: "payment_time", label: "Time", render: (p) => formatDateTime(p.payment_time) },
  { key: "payment_type", label: "Type", render: (p) => (p.payment_type === "refund" ? "Refund" : "Charge") },
  { key: "payment_method", label: "Method", render: (p) => PAYMENT_METHOD_LABEL[p.payment_method] ?? p.payment_method },
  { key: "transaction_ref", label: "Reference" },
  { key: "amount", label: "Amount", align: "right",
    render: (p) => (p.payment_type === "refund" ? `− ${formatTRY(p.amount)}` : formatTRY(p.amount)) },
];

const cancellationColumns = [
  { key: "ticket_no", label: "Ticket" },
  { key: "cancel_time", label: "Time", render: (c) => formatDateTime(c.cancel_time) },
  { key: "reason", label: "Reason", render: (c) => (c.caused_by_trip_cancellation ? "Trip cancelled by the company" : c.reason || "–") },
  { key: "refund_amount", label: "Refund", align: "right", render: (c) => formatTRY(c.refund_amount) },
];

/** tickets -> [{segment_no, trip_id, trip_code, route, departure_time, arrival_time, tickets: [...]}] */
function groupBySegment(tickets) {
  const groups = new Map();
  for (const t of tickets) {
    if (!groups.has(t.segment_no)) {
      groups.set(t.segment_no, { segment_no: t.segment_no, trip_id: t.trip_id, trip_code: t.trip_code, route: t.route,
        departure_time: t.departure_time, arrival_time: t.arrival_time, tickets: [] });
    }
    groups.get(t.segment_no).tickets.push(t);
  }
  return [...groups.values()];
}

const canRate = (seg) => new Date(seg.arrival_time) < new Date()
  && seg.tickets.some((t) => t.ticket_status === "used" || t.ticket_status === "confirmed");

export default function BookingDetailPage() {
  const { id } = useParams();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const { data: b, error, loading, reload } = useLoad(() => cApi.booking(id), [id]);
  const [showCancel, setShowCancel] = useState(false);
  const [notice, setNotice] = useState(null);

  if (loading && !b) return <Page title="Reservation"><Spinner /></Page>;
  if (error) {
    return (
      <Page title="Reservation">
        <ErrorBanner error={error.status === 404 ? "This reservation does not exist or is not yours." : error} />
        <Link to="/bookings">Back to my reservations</Link>
      </Page>
    );
  }

  const cancellable = b.period === "active" && b.active_tickets > 0;
  const created = params.get("new") === "1" && !notice;

  return (
    <Page title={`Reservation ${b.pnr_code}`}
      actions={<>
        <Button variant="secondary" onClick={() => navigate("/bookings")}>All reservations</Button>
        {cancellable && <Button variant="danger" onClick={() => setShowCancel(true)}>Cancel reservation</Button>}
      </>}>
      {created && <Notice type="success">Booking {b.pnr_code} confirmed. A confirmation was added to your notifications.</Notice>}
      <Notice type="success">{notice}</Notice>

      <div className="card">
        <dl className="c-kv">
          <dt>Status</dt><dd><StatusBadge map={BOOKING_STATUS} value={b.booking_status} /></dd>
          <dt>Type</dt><dd>{TRIP_TYPE_LABEL[b.trip_type] ?? b.trip_type}</dd>
          <dt>Booked at</dt><dd>{formatDateTime(b.booking_time)}</dd>
          {b.discount_code && <><dt>Discount</dt><dd>{b.discount_code} (− {formatTRY(b.discount_amount)})</dd></>}
          <dt>Total paid for tickets</dt><dd className="c-total">{formatTRY(b.total_price)}</dd>
        </dl>
      </div>

      {groupBySegment(b.tickets).map((seg) => (
        <div className="card" key={seg.segment_no}>
          <div className="c-section-head">
            <h2>{segmentLabel(b.trip_type, seg.segment_no)}: {seg.route}</h2>
            {canRate(seg) && (
              <Button variant="secondary" onClick={() => navigate(`/reviews/new?trip_id=${seg.trip_id}`)}>Rate this trip</Button>
            )}
          </div>
          <p className="muted small">
            <Link to={`/trips/${seg.trip_id}`}>{seg.trip_code}</Link> · {formatDateTime(seg.departure_time)} → {formatDateTime(seg.arrival_time)}
          </p>
          <DataTable columns={ticketColumns} rows={seg.tickets} rowKey="ticket_no" />
        </div>
      ))}

      <div className="card">
        <h2>Payments</h2>
        <DataTable columns={paymentColumns} rows={b.payments} rowKey="payment_id" empty="No payments." />
      </div>

      {b.cancellations.length > 0 && (
        <div className="card">
          <h2>Cancellations</h2>
          <DataTable columns={cancellationColumns} rows={b.cancellations} rowKey="cancellation_id" />
        </div>
      )}

      <CancelDialog booking={b} open={showCancel} onClose={() => setShowCancel(false)}
        onCancelled={(res) => {
          setShowCancel(false);
          setNotice(`Reservation cancelled. Refund of ${formatTRY(res.refund_total)} issued.`);
          reload();
        }} />
    </Page>
  );
}
