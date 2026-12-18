import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { api } from "../../api/client";
import { formatDateTime, formatMinutes } from "../../api/format";
import Button from "../../components/Button";
import ConfirmDialog from "../../components/ConfirmDialog";
import DataTable from "../../components/DataTable";
import ErrorBanner from "../../components/ErrorBanner";
import FormField from "../../components/FormField";
import Notice from "../../components/Notice";
import Page from "../../components/Page";
import Spinner from "../../components/Spinner";
import { CLASS_LABEL, money, Occupancy, StatusChip, toLocalInput } from "./ui";
import useLoad from "./useLoad";
import "./d.css";

const MESSAGES = { VEHICLE_BUSY: "The vehicle already runs another trip at the new time." };

function FareRow({ trip, fare, editable, onSaved }) {
  const [price, setPrice] = useState(fare.price);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.patch(`/company/trips/${trip}/fares/${fare.fare_class}`, { price: Number(price) });
      onSaved(`${CLASS_LABEL[fare.fare_class]} price changed to ${money(price)}. Tickets already sold keep their price.`);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };
  if (!editable) return money(fare.price);
  return (
    <div>
      <div className="d-inline-price">
        <input type="number" min="1" step="0.01" value={price} onChange={(e) => setPrice(e.target.value)} aria-label="price" />
        <Button variant="secondary" loading={busy} disabled={Number(price) === Number(fare.price)} onClick={save}>Save</Button>
      </div>
      {error && <div className="field-msg error">{error.message}</div>}
    </div>
  );
}

export default function TripDetailPage() {
  const { id } = useParams();
  const [params] = useSearchParams();
  const trip = useLoad(`/company/trips/${id}`);
  const manifest = useLoad(`/company/trips/${id}/passengers`);
  const [msg, setMsg] = useState(params.get("new") ? "The trip has been created and is now visible in the search." : null);
  const [dialog, setDialog] = useState(null);         // "delay" | "cancel" | "complete"
  const [form, setForm] = useState({});
  const [busy, setBusy] = useState(false);
  const [dlgError, setDlgError] = useState(null);

  if (trip.loading) return <Spinner />;
  if (trip.error) return <Page title="Trip"><ErrorBanner error={trip.error} /></Page>;
  const t = trip.data;
  const open = ["scheduled", "delayed"].includes(t.trip_status);
  const reload = () => { trip.reload(); manifest.reload(); };

  const openDialog = (kind) => {
    setDlgError(null);
    setForm(kind === "delay" ? { dep: toLocalInput(t.departure_time), arr: toLocalInput(t.arrival_time) } : { reason: "" });
    setDialog(kind);
  };
  const run = async () => {
    setBusy(true);
    setDlgError(null);
    try {
      if (dialog === "delay") {
        const r = await api.post(`/company/trips/${id}/delay`, { new_departure_time: form.dep, new_arrival_time: form.arr });
        setMsg(`The trip now departs ${formatDateTime(r.departure_time)}. ${r.bookings_notified} booking(s) were notified.`);
      } else if (dialog === "cancel") {
        const r = await api.post(`/company/trips/${id}/cancel`, { reason: form.reason });
        setMsg(`The trip has been cancelled. ${r.tickets_cancelled} ticket(s) were refunded in full (${money(r.refund_total)}) and ${r.customers_notified} customer(s) were notified.`);
      } else {
        const r = await api.post(`/company/trips/${id}/complete`);
        setMsg(`The trip is completed; ${r.tickets_used} ticket(s) were marked as used. Passengers can now review it.`);
      }
      setDialog(null);
      reload();
    } catch (err) {
      setDlgError(MESSAGES[err.code] ? { message: MESSAGES[err.code] } : err);
    } finally {
      setBusy(false);
    }
  };

  const sold = t.fares.reduce((n, f) => n + f.sold_seats, 0);
  const total = t.fares.reduce((n, f) => n + f.total_seats, 0);

  return (
    <Page title={<>{t.trip_code} <StatusChip status={t.trip_status} /></>} actions={
      <div style={{ display: "flex", gap: "0.5rem" }}>
        {open && t.is_future && <Button variant="secondary" onClick={() => openDialog("delay")}>Delay</Button>}
        {open && t.has_arrived && <Button onClick={() => openDialog("complete")}>Mark completed</Button>}
        {open && t.is_future && <Button variant="danger" onClick={() => openDialog("cancel")}>Cancel trip</Button>}
      </div>}>
      <p><Link to="/company/trips">← All trips</Link></p>
      <Notice type="success">{msg}</Notice>
      <div className="d-split">
        <div className="card">
          <h2>Details</h2>
          <dl className="d-kv">
            <dt>Route</dt><dd>{t.route_name}<div className="muted small">{t.origin_station} → {t.destination_station}</div></dd>
            <dt>Departure</dt><dd>{formatDateTime(t.departure_time)}</dd>
            <dt>Arrival</dt><dd>{formatDateTime(t.arrival_time)} ({formatMinutes(t.duration_min)})</dd>
            <dt>Vehicle</dt><dd>{t.vehicle_model}</dd>
            <dt>Policy</dt><dd>{t.policy_name}</dd>
            <dt>Seats sold</dt><dd><Occupancy sold={sold} total={total} /></dd>
            {t.trip_status === "cancelled" && <><dt>Cancelled</dt><dd>{formatDateTime(t.cancel_time)} – {t.cancel_reason}</dd></>}
          </dl>
        </div>
        <div className="card">
          <h2>Fares</h2>
          <DataTable rows={t.fares} rowKey="fare_class"
            columns={[
              { key: "fare_class", label: "Class", render: (f) => CLASS_LABEL[f.fare_class] },
              { key: "price", label: "Price", render: (f) => <FareRow trip={id} fare={f} editable={open && t.is_future} onSaved={(m) => { setMsg(m); trip.reload(); }} /> },
              { key: "baggage_allowance", label: "Baggage", render: (f) => `${f.baggage_allowance} kg` },
              { key: "occ", label: "Sold", align: "right", render: (f) => `${f.sold_seats} / ${f.total_seats}` },
            ]} />
        </div>
      </div>
      <h2>Passengers</h2>
      <ErrorBanner error={manifest.error} />
      {manifest.loading ? <Spinner /> : (
        <DataTable rows={manifest.data?.items ?? []} rowKey={undefined} empty="No passengers yet."
          columns={[
            { key: "seat_no", label: "Seat" },
            { key: "passenger", label: "Passenger", render: (p) => <>{p.passenger}<div className="muted small">{p.passenger_type}</div></> },
            { key: "fare_class", label: "Class", render: (p) => CLASS_LABEL[p.fare_class] },
            { key: "pnr_code", label: "PNR" },
            { key: "customer_email", label: "Booked by" },
            { key: "price_paid", label: "Paid", align: "right", render: (p) => money(p.price_paid) },
            { key: "ticket_status", label: "Status" },
          ]} />
      )}
      <ConfirmDialog open={dialog === "delay"} title={`Delay ${t.trip_code}`} busy={busy} confirmLabel="Save new times"
        message="Every customer with a ticket on this trip is notified." onConfirm={run} onCancel={() => setDialog(null)}>
        <ErrorBanner error={dlgError} />
        <div className="form-row">
          <FormField label="New departure"><input type="datetime-local" value={form.dep ?? ""} onChange={(e) => setForm({ ...form, dep: e.target.value })} /></FormField>
          <FormField label="New arrival"><input type="datetime-local" value={form.arr ?? ""} onChange={(e) => setForm({ ...form, arr: e.target.value })} /></FormField>
        </div>
      </ConfirmDialog>
      <ConfirmDialog open={dialog === "cancel"} title={`Cancel ${t.trip_code}?`} busy={busy} danger confirmLabel="Cancel trip" cancelLabel="Keep trip"
        message={`All ${sold} passenger(s) will be refunded in full and notified, and the waiting list is closed. This cannot be undone.`}
        onConfirm={run} onCancel={() => setDialog(null)}>
        <ErrorBanner error={dlgError} />
        <FormField label="Reason (shown to the passengers)"><textarea rows={3} value={form.reason ?? ""} onChange={(e) => setForm({ ...form, reason: e.target.value })} /></FormField>
      </ConfirmDialog>
      <ConfirmDialog open={dialog === "complete"} title={`Mark ${t.trip_code} as completed?`} busy={busy} confirmLabel="Mark completed"
        message="All tickets of the trip become 'used', and passengers can write a review." onConfirm={run} onCancel={() => setDialog(null)}>
        <ErrorBanner error={dlgError} />
      </ConfirmDialog>
    </Page>
  );
}
