// Seat map component – OWNER: Part B (this is Part A's placeholder with the final props; Part B replaces it).
//
//   <SeatMap seats={seats}                 // [{seat_no, seat_class, seat_position, is_taken}] from GET /api/trips/:id/seats
//            selectable={true}             // false = read-only (trip details page)
//            selected={["2A"]}             // seat numbers currently chosen
//            allowedClass="economy"        // only seats of this class can be chosen (null = any)
//            onToggle={(seatNo) => ...} /> // called when a free, allowed seat is clicked
export default function SeatMap({ seats = [], selectable = false, selected = [], allowedClass = null, onToggle = () => {} }) {
  return (
    <div className="seatmap-placeholder">
      {seats.map((s) => {
        const allowed = !allowedClass || s.seat_class === allowedClass;
        const isSel = selected.includes(s.seat_no);
        return (
          <button key={s.seat_no} type="button"
            className={`seat${s.is_taken ? " taken" : ""}${isSel ? " selected" : ""}`}
            disabled={!selectable || s.is_taken || !allowed}
            title={`${s.seat_no} · ${s.seat_class} · ${s.seat_position}`}
            onClick={() => onToggle(s.seat_no)}>
            {s.seat_no}
          </button>
        );
      })}
    </div>
  );
}
