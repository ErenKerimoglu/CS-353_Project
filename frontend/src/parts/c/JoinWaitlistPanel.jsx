// Part C – "This fare class is fully booked" panel (wireframe waitlist.png): choose the seats needed and
// join the waiting list. Used on the /book page when a fare has fewer free seats than passengers.
//
//   <JoinWaitlistPanel trip={{trip_id, trip_code, origin, destination, departure_time}}
//                      fareClass="economy" seats={2} onJoined={(r) => ...} />
import { useState } from "react";
import { Link } from "react-router-dom";
import Button from "../../components/Button";
import ErrorBanner from "../../components/ErrorBanner";
import FormField from "../../components/FormField";
import Notice from "../../components/Notice";
import { formatDateTime } from "../../api/format";
import { cApi } from "./api";
import { MAX_PASSENGERS } from "./bookUrl";
import { FARE_CLASS_LABEL } from "./labels";

export default function JoinWaitlistPanel({ trip, fareClass, seats = 1, onJoined = () => {} }) {
  const [count, setCount] = useState(Math.min(Math.max(seats, 1), MAX_PASSENGERS));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [joined, setJoined] = useState(null);         // {entry_id, queue_position}

  const join = async () => {
    setBusy(true); setError(null);
    try {
      const r = await cApi.joinWaitlist(trip.trip_id, fareClass, count);
      setJoined(r);
      onJoined(r);
    } catch (err) {
      setError(err.code === "ALREADY_WAITLISTED"
        ? "You are already on the waiting list for this fare – see your waiting list."
        : err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="card">
      <h2>This fare class is fully booked</h2>
      <p>
        {trip.trip_code} · {trip.origin} → {trip.destination} · {FARE_CLASS_LABEL[fareClass] ?? fareClass}
        {" "}· {formatDateTime(trip.departure_time)}
      </p>
      <ErrorBanner error={error} />
      {joined ? (
        <Notice type="success">
          You are number <strong>{joined.queue_position}</strong> in the queue. If a ticket of this fare is cancelled,
          the first customer in the queue is offered the seat for 2 hours. <Link to="/waitlist">My waiting list</Link>
        </Notice>
      ) : (
        <div className="form-row" style={{ alignItems: "end" }}>
          <FormField label="Seats needed">
            <select value={count} onChange={(e) => setCount(Number(e.target.value))}>
              {Array.from({ length: MAX_PASSENGERS }, (_, i) => i + 1).map((n) => <option key={n} value={n}>{n}</option>)}
            </select>
          </FormField>
          <Button onClick={join} loading={busy}>Join the waiting list</Button>
        </div>
      )}
    </div>
  );
}
