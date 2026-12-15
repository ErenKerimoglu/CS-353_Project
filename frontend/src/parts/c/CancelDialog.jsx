// Part C – "Cancel booking X?" dialog (wireframe cancel.png): refund preview per ticket, total, reason.
// Whole-booking cancellation only (PART_C §C2). Used by the reservations list and the booking page.
//
//   <CancelDialog booking={{booking_id, pnr_code}} open={show}
//                 onClose={() => setShow(false)} onCancelled={(result) => ...} />
import { useEffect, useState } from "react";
import ConfirmDialog from "../../components/ConfirmDialog";
import ErrorBanner from "../../components/ErrorBanner";
import FormField from "../../components/FormField";
import Spinner from "../../components/Spinner";
import { formatTRY } from "../../api/format";
import { cApi } from "./api";

export default function CancelDialog({ booking, open, onClose, onCancelled }) {
  const [preview, setPreview] = useState(null);      // {items, refund_total}
  const [tickets, setTickets] = useState({});         // ticket_no -> ticket of the booking (names, trip codes)
  const [loadError, setLoadError] = useState(null);
  const [error, setError] = useState(null);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);

  const bookingId = booking?.booking_id;
  useEffect(() => {
    if (!open || !bookingId) return;
    let alive = true;
    setPreview(null); setLoadError(null); setError(null); setReason("");
    Promise.all([cApi.refundPreview(bookingId), cApi.booking(bookingId)])
      .then(([p, detail]) => {
        if (!alive) return;
        setPreview(p);
        setTickets(Object.fromEntries(detail.tickets.map((t) => [t.ticket_no, t])));
      })
      .catch((err) => alive && setLoadError(err));
    return () => { alive = false; };
  }, [open, bookingId]);

  if (!open || !booking) return null;
  const nothing = preview && preview.items.length === 0;

  const confirm = async () => {
    if (nothing || !preview) { onClose(); return; }
    setBusy(true); setError(null);
    try {
      const result = await cApi.cancelBooking(booking.booking_id, reason.trim() || null);
      onCancelled(result);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <ConfirmDialog open title={`Cancel booking ${booking.pnr_code}?`} danger busy={busy}
      confirmLabel={nothing ? "Close" : "Cancel all tickets"} cancelLabel="Keep booking"
      onConfirm={confirm} onCancel={onClose}>
      <ErrorBanner error={loadError || error} />
      {!preview && !loadError && <Spinner label="Calculating refund…" />}
      {nothing && <p>This booking has no tickets that can still be cancelled (already cancelled or departed).</p>}
      {preview && !nothing && (
        <>
          <div className="table-wrap">
            <table className="table c-refund">
              <thead>
                <tr>
                  <th>Ticket</th><th style={{ textAlign: "right" }}>Paid</th>
                  <th style={{ textAlign: "right" }}>Hours left</th><th>Rule</th>
                  <th style={{ textAlign: "right" }}>Refund</th>
                </tr>
              </thead>
              <tbody>
                {preview.items.map((it) => {
                  const t = tickets[it.ticket_no];
                  return (
                    <tr key={it.ticket_no}>
                      <td className="c-wrap">
                        {it.ticket_no} · {t ? t.passenger : "–"}
                        {t && <div className="muted small">{t.trip_code}</div>}
                      </td>
                      <td style={{ textAlign: "right" }}>{formatTRY(it.price_paid)}</td>
                      <td style={{ textAlign: "right" }}>{it.hours_left}</td>
                      <td>{it.rule_no == null ? "too late: no refund"
                        : `${it.refund_percentage}%${it.cancellation_fee > 0 ? ` − ${formatTRY(it.cancellation_fee)}` : ""}`}</td>
                      <td style={{ textAlign: "right" }}>{formatTRY(it.refund_amount)}</td>
                    </tr>
                  );
                })}
                <tr>
                  <td colSpan={4} className="c-total c-wrap">Total refund (to the card used)</td>
                  <td style={{ textAlign: "right" }} className="c-total">{formatTRY(preview.refund_total)}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <div style={{ marginTop: "1rem" }}>
            <FormField label="Reason (optional)">
              <input value={reason} maxLength={500} onChange={(e) => setReason(e.target.value)}
                placeholder="e.g. change of plans" />
            </FormField>
          </div>
        </>
      )}
    </ConfirmDialog>
  );
}
