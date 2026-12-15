// Part C – /book step 3 "Seats": per segment Part B's SeatMap (selectable, only the chosen class),
// passenger tabs choose who gets the clicked seat; passengers without a seat are assigned automatically.
import { useState } from "react";
import Button from "../../components/Button";
import SeatMap from "../b/SeatMap";
import { FARE_CLASS_LABEL, segmentLabel } from "./labels";
import { Tabs } from "./ui";

export default function BookSeatsStep({ booking, segments, passengers, onToggle, onAutoAll }) {
  const [active, setActive] = useState(0);
  const tabs = passengers.map((p, i) => ({
    value: i, label: `${i + 1}. ${`${p.first_name} ${p.last_name}`.trim() || `Passenger ${i + 1}`}`,
  }));

  return (
    <>
      <p className="muted">
        Choose the passenger, then click a free seat. Click the seat again to undo. Passengers without a chosen
        seat get the first free seat automatically.
      </p>
      {passengers.length > 1 && <Tabs tabs={tabs} value={active} onChange={setActive} />}
      {segments.map((s) => (
        <div className="card" key={s.segment_no}>
          <div className="c-section-head">
            <h2>{segmentLabel(booking.type, s.segment_no)} · {s.trip.trip_code}</h2>
            <Button variant="link" onClick={() => onAutoAll(s.segment_no)}>Assign automatically</Button>
          </div>
          <p className="muted small">{FARE_CLASS_LABEL[s.fare_class]} seats can be chosen; grey seats are taken.</p>
          <SeatMap seats={s.seats} selectable allowedClass={s.fare_class}
            selected={passengers.map((p) => p.seats[s.segment_no]).filter(Boolean)}
            onToggle={(seatNo) => onToggle(s.segment_no, active, seatNo)} />
          <ul className="small" style={{ marginBottom: 0 }}>
            {passengers.map((p, i) => (
              <li key={i}>{tabs[i].label}: <strong>{p.seats[s.segment_no] ?? "automatic"}</strong></li>
            ))}
          </ul>
        </div>
      ))}
    </>
  );
}
