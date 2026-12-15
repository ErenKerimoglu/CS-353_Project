// Part C – /book step 1 "Trip summary": every segment with times, company, class, price and free seats.
// A fare with fewer free seats than passengers shows the waiting-list panel instead of allowing to continue.
import Notice from "../../components/Notice";
import { formatDateTime, formatMinutes, formatTRY } from "../../api/format";
import JoinWaitlistPanel from "./JoinWaitlistPanel";
import { FARE_CLASS_LABEL, TRIP_TYPE_LABEL, segmentLabel } from "./labels";

/** segments whose chosen fare has fewer free seats than passengers */
export const fullSegments = (segments, passengers) =>
  segments.filter((s) => (s.fare?.available_seats ?? 0) < passengers);

export default function BookTripStep({ booking, segments, passengers }) {
  const full = fullSegments(segments, passengers);
  return (
    <>
      {booking.waitlistEntry && (
        <Notice type="info">You are booking a seat offered to you from the waiting list.</Notice>
      )}
      {segments.map((s) => (
        <div className="card" key={s.segment_no}>
          <div className="c-section-head">
            <h2>{segmentLabel(booking.type, s.segment_no)}: {s.trip.origin} → {s.trip.destination}</h2>
            <span className="muted">{s.trip.trip_code} · {s.trip.company_name}</span>
          </div>
          <dl className="c-kv">
            <dt>Departure</dt><dd>{formatDateTime(s.trip.departure_time)}</dd>
            <dt>Arrival</dt><dd>{formatDateTime(s.trip.arrival_time)} ({formatMinutes(s.trip.duration_min)})</dd>
            <dt>Class</dt><dd>{FARE_CLASS_LABEL[s.fare_class] ?? s.fare_class}
              {s.fare ? ` · baggage ${s.fare.baggage_allowance} kg` : ""}</dd>
            <dt>Price</dt><dd>{s.fare ? `${formatTRY(s.fare.price)} per passenger` : "–"}</dd>
            <dt>Free seats</dt><dd>{s.fare ? s.fare.available_seats : "–"}</dd>
          </dl>
          {!s.fare && <Notice type="warning">This trip has no {s.fare_class} fare.</Notice>}
        </div>
      ))}
      {full.length > 0 && (
        <>
          <Notice type="warning">
            Not enough seats for {passengers} passenger(s) in the chosen class. You can join the waiting list
            and you will be offered a seat as soon as one is released.
          </Notice>
          {full.filter((s) => s.fare).map((s) => (
            <JoinWaitlistPanel key={s.segment_no} fareClass={s.fare_class} seats={passengers}
              trip={{ ...s.trip, trip_id: s.trip_id }} />
          ))}
        </>
      )}
      <p className="muted small">{TRIP_TYPE_LABEL[booking.type]} · {passengers} passenger(s)</p>
    </>
  );
}
