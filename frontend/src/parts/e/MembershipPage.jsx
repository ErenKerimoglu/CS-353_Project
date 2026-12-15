// /loyalty/:membershipNo – tier and balance cards plus the point history.
// Wireframe: loyalty_dashboard.png
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../../api/client";
import { formatDate, formatDateTime, formatTRY } from "../../api/format";
import DataTable from "../../components/DataTable";
import ErrorBanner from "../../components/ErrorBanner";
import Page from "../../components/Page";
import Spinner from "../../components/Spinner";
import { formatMultiplier, formatPoints, tierProgress } from "./loyaltyFormat";
import "./loyalty.css";

const columns = [
  { key: "transaction_time", label: "Date", render: (r) => formatDateTime(r.transaction_time) },
  { key: "transaction_type", label: "Type" },
  {
    key: "points", label: "Points", align: "right",
    render: (r) => (
      <span className={r.points > 0 ? "ly-plus" : "ly-minus"}>
        {r.points > 0 ? "+" : "−"}{formatPoints(Math.abs(r.points))}
      </span>
    ),
  },
  { key: "pnr_code", label: "Booking", render: (r) => r.pnr_code ?? "–" },
];

export default function MembershipPage() {
  const { membershipNo } = useParams();
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    setData(null);
    setError(null);
    api.get(`/loyalty/memberships/${membershipNo}/history`).then(setData).catch(setError);
  }, [membershipNo]);

  if (error) {
    return (
      <Page title="Loyalty membership">
        <ErrorBanner error={error} />
        <Link to="/loyalty">← Back to my memberships</Link>
      </Page>
    );
  }
  if (!data) return <Page title="Loyalty membership"><Spinner /></Page>;

  const m = data.membership;
  return (
    <Page title={`${m.program_name} — membership #${m.membership_no}`} actions={<Link to="/loyalty">← All memberships</Link>}>
      <div className="ly-grid">
        <div className="card">
          <div className="ly-label">Current tier</div>
          <div>
            <span className="ly-big">{m.tier_name}</span>{" "}
            <span className="muted">({formatMultiplier(m.bonus_multiplier)} points)</span>
          </div>
          <div className="muted small">Lifetime points: {formatPoints(m.lifetime_points)}</div>
          <div className="ly-progress"><span style={{ width: `${tierProgress(m)}%` }} /></div>
          <div className="muted small">
            {m.next_tier ? `${formatPoints(m.points_to_next_tier)} points to ${m.next_tier}` : "Highest tier reached"}
          </div>
          {m.perks.length > 0 && <ul className="ly-perks small">{m.perks.map((p) => <li key={p}>{p}</li>)}</ul>}
        </div>
        <div className="card">
          <div className="ly-label">Points balance</div>
          <div className="ly-big">{formatPoints(m.points_balance)} points</div>
          <div className="muted">= {formatTRY(m.balance_value_try)} to spend on {m.company_name} bookings</div>
          <div className="muted small" style={{ marginTop: "0.5rem" }}>
            Member since {formatDate(m.enrollment_date)} · 1 point = {formatTRY(m.point_value)}
          </div>
        </div>
      </div>

      <h2>Point history</h2>
      <DataTable columns={columns} rows={data.items} rowKey="transaction_no"
                 empty="No points yet. Book a trip with this company to earn points." />
    </Page>
  );
}
