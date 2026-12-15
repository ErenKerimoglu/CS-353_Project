// Loyalty points box used in Part C's payment step. OWNER: Part E. Wireframe: loyalty_redeem.png
//
//   <RedeemPoints tripIds={[1, 2]}          // trips of the booking
//                 total={2340}              // amount to pay before points (TRY)
//                 onChange={(r) => ...} />  // r = {membership_no, points, value} or null
//
// Renders nothing when the customer has no membership with points in a program of a company that
// operates one of the trips. The points are limited to min(balance, floor(total / point_value)).
// The server checks everything again when the booking is created (trg_check_redeem).
import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../../api/client";
import { formatTRY } from "../../api/format";
import Button from "../../components/Button";
import FormField from "../../components/FormField";
import { formatPoints } from "./loyaltyFormat";
import "./loyalty.css";

const valueOf = (points, pointValue) => Math.round(points * Number(pointValue) * 100) / 100;

export default function RedeemPoints({ tripIds = [], total = 0, onChange = () => {} }) {
  const [memberships, setMemberships] = useState([]);
  const [selectedNo, setSelectedNo] = useState(null);
  const [points, setPoints] = useState("");
  const [applied, setApplied] = useState(null);         // {membership_no, points, value} sent to the parent
  const onChangeRef = useRef(onChange);
  onChangeRef.current = onChange;

  const tripKey = tripIds.join(",");
  useEffect(() => {
    if (!tripKey) return undefined;
    let cancelled = false;
    api.get("/loyalty/eligible", { trip_ids: tripKey })
      .then((d) => {
        if (cancelled) return;
        const usable = d.items.filter((m) => m.points_balance > 0);
        setMemberships(usable);
        setSelectedNo(usable[0]?.membership_no ?? null);
      })
      .catch(() => !cancelled && setMemberships([]));      // loyalty is optional: hide the box on errors
    return () => { cancelled = true; };
  }, [tripKey]);

  const selected = memberships.find((m) => m.membership_no === selectedNo) ?? null;
  const maxPoints = useMemo(() => {
    if (!selected) return 0;
    return Math.max(0, Math.min(selected.points_balance, Math.floor(Number(total) / Number(selected.point_value))));
  }, [selected, total]);

  const apply = (r) => {
    setApplied(r);
    onChangeRef.current(r);
  };

  // the total may go down (e.g. a discount code): keep the applied points within the new limit
  useEffect(() => {
    if (!applied || !selected) return;
    if (applied.points > maxPoints) {
      apply(maxPoints > 0
        ? { membership_no: applied.membership_no, points: maxPoints, value: valueOf(maxPoints, selected.point_value) }
        : null);
      setPoints(maxPoints > 0 ? String(maxPoints) : "");
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [maxPoints]);

  if (memberships.length === 0) return null;

  const n = Number(points);
  const valid = points !== "" && Number.isInteger(n) && n > 0 && n <= maxPoints;
  const preview = valid ? valueOf(n, selected.point_value) : 0;

  const choose = (e) => {
    setSelectedNo(Number(e.target.value));
    setPoints("");
    if (applied) apply(null);
  };

  return (
    <div className="ly-redeem" data-testid="redeem-points">
      <h3>
        Use {selected.program_name} points{" "}
        <span className="muted small" style={{ fontWeight: 400 }}>
          balance {formatPoints(selected.points_balance)} points ({formatTRY(valueOf(selected.points_balance, selected.point_value))})
        </span>
      </h3>
      <div className="form-row">
        {memberships.length > 1 && (
          <FormField label="Program">
            <select value={selectedNo ?? ""} onChange={choose}>
              {memberships.map((m) => (
                <option key={m.membership_no} value={m.membership_no}>
                  {m.program_name} ({m.company_name}) – {formatPoints(m.points_balance)} points
                </option>
              ))}
            </select>
          </FormField>
        )}
        <FormField label="Points to redeem" hint={`at most ${formatPoints(maxPoints)}`}
                   error={points !== "" && !valid ? `Enter a whole number between 1 and ${formatPoints(maxPoints)}.` : null}>
          <input type="number" min="1" max={maxPoints} step="1" value={points} disabled={maxPoints === 0}
                 onChange={(e) => setPoints(e.target.value)} />
        </FormField>
        <FormField label="Value" hint="taken off the total">
          <input readOnly value={`= ${formatTRY(preview)}`} tabIndex={-1} />
        </FormField>
        <div className="ly-inline" style={{ paddingBottom: "0.1rem" }}>
          <Button variant="secondary" disabled={!valid}
                  onClick={() => apply({ membership_no: selected.membership_no, points: n, value: preview })}>
            Apply
          </Button>
          {applied && <Button variant="link" onClick={() => { setPoints(""); apply(null); }}>Remove</Button>}
        </div>
      </div>
      {applied && (
        <p className="small" style={{ margin: "0.5rem 0 0", color: "var(--success)" }}>
          {formatPoints(applied.points)} points applied: −{formatTRY(applied.value)}
        </p>
      )}
    </div>
  );
}
