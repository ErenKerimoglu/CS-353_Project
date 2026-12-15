// Seat map of a vehicle (Part B). Used read-only on the trip page and for seat selection in Part C.
//
//   <SeatMap seats={seats}                 // [{seat_no, seat_class, seat_position, is_taken}] from GET /api/trips/:id/seats
//            selectable={true}             // false = read-only
//            selected={["2A"]}             // seat numbers currently chosen
//            allowedClass="economy"        // only seats of this class can be chosen (null = any)
//            onToggle={(seatNo) => ...} /> // called when a free, allowed seat is clicked
import "./b.css";

const CLASS_ORDER = ["first", "business", "economy"];

/** "10A" -> { row: 10, letter: "A" } */
function parseSeatNo(seatNo) {
  const m = /^(\d+)(.*)$/.exec(seatNo);
  return m ? { row: Number(m[1]), letter: m[2] } : { row: 0, letter: seatNo };
}

/** Rows in number order; every row has one cell per letter, so the columns line up. */
function layout(seats) {
  const cells = seats.map((s) => ({ ...s, ...parseSeatNo(s.seat_no) }));
  const letters = [...new Set(cells.map((c) => c.letter))].sort();
  const isAisle = (letter) => cells.some((c) => c.letter === letter && c.seat_position === "aisle");
  // the corridor runs between two neighbouring aisle seats
  const corridorBefore = new Set(letters.filter((l, i) => i > 0 && isAisle(letters[i - 1]) && isAisle(l)));
  const rows = [...new Set(cells.map((c) => c.row))].sort((a, b) => a - b).map((row) => ({
    row,
    cells: letters.map((letter) => ({
      letter,
      corridor: corridorBefore.has(letter),
      seat: cells.find((c) => c.row === row && c.letter === letter) ?? null,
    })),
  }));
  return rows;
}

export default function SeatMap({ seats = [], selectable = false, selected = [], allowedClass = null, onToggle = () => {} }) {
  if (seats.length === 0) return <div className="empty">No seat map available.</div>;
  const classes = CLASS_ORDER.filter((c) => seats.some((s) => s.seat_class === c));

  const renderSeat = (s) => {
    const isSelected = selected.includes(s.seat_no);
    const allowed = !allowedClass || s.seat_class === allowedClass;
    const state = s.is_taken ? "taken" : isSelected ? "selected" : allowed ? "free" : "other class";
    const className = `b-seat b-seat-${s.seat_class}${s.is_taken ? " is-taken" : isSelected ? " is-selected" : ""}${allowed ? "" : " is-blocked"}`;
    const label = `Seat ${s.seat_no}, ${s.seat_class}, ${s.seat_position}, ${state}`;
    if (!selectable) return <span className={className} role="img" aria-label={label} title={label}>{s.seat_no}</span>;
    return (
      <button type="button" className={className} aria-label={label} title={label} aria-pressed={isSelected}
        disabled={s.is_taken || !allowed} onClick={() => onToggle(s.seat_no)}>
        {s.seat_no}
      </button>
    );
  };

  return (
    <div className="b-seatmap">
      {classes.map((cls) => (
        <section key={cls}>
          <h3 className="b-seat-class">{cls}</h3>
          {layout(seats.filter((s) => s.seat_class === cls)).map(({ row, cells }) => (
            <div key={row} className="b-seat-row">
              {cells.map(({ letter, corridor, seat }) => (
                <span key={letter} className={corridor ? "b-seat-cell b-corridor" : "b-seat-cell"}>
                  {seat && renderSeat(seat)}
                </span>
              ))}
            </div>
          ))}
        </section>
      ))}
      <div className="b-legend small muted" aria-hidden="true">
        <span><i className="b-seat" /> free</span>
        <span><i className="b-seat is-taken" /> taken</span>
        {selectable && <span><i className="b-seat is-selected" /> selected</span>}
        {classes.includes("business") && <span><i className="b-seat b-seat-business" /> business</span>}
      </div>
    </div>
  );
}
