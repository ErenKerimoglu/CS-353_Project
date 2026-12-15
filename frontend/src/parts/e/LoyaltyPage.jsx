// /loyalty – customer: "My memberships" cards and "Join a program" list.
// Wireframes: loyalty_dashboard.png, loyalty_browse.png
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { formatTRY } from "../../api/format";
import Button from "../../components/Button";
import ErrorBanner from "../../components/ErrorBanner";
import Notice from "../../components/Notice";
import Page from "../../components/Page";
import Spinner from "../../components/Spinner";
import { formatMultiplier, formatPoints, tierProgress } from "./loyaltyFormat";
import "./loyalty.css";

export function MembershipCard({ m, showHistoryLink = true }) {
  return (
    <div className="card" data-testid={`membership-${m.membership_no}`}>
      <div className="ly-card-head">
        <h2>{m.program_name}</h2>
        <span className="muted small">{m.company_name}</span>
      </div>
      <div className="ly-chips">
        <span className="ly-badge">{m.tier_name}</span>
        <span className="muted small">{formatMultiplier(m.bonus_multiplier)} points</span>
        {!m.program_active && <span className="ly-badge paused">Program paused</span>}
      </div>

      <div className="ly-label">Points balance</div>
      <div className="ly-big">{formatPoints(m.points_balance)} points</div>
      <div className="muted small">= {formatTRY(m.balance_value_try)} to spend on {m.company_name} bookings</div>

      <div className="ly-progress" aria-label="progress to the next tier">
        <span style={{ width: `${tierProgress(m)}%` }} />
      </div>
      <div className="small muted">
        Lifetime {formatPoints(m.lifetime_points)} points ·{" "}
        {m.next_tier ? `${formatPoints(m.points_to_next_tier)} points to ${m.next_tier}` : "Highest tier reached"}
      </div>

      {m.perks?.length > 0 && (
        <ul className="ly-perks small">
          {m.perks.map((p) => <li key={p}>{p}</li>)}
        </ul>
      )}
      {showHistoryLink && (
        <p className="small" style={{ marginBottom: 0 }}>
          <Link to={`/loyalty/${m.membership_no}`}>Point history →</Link>
        </p>
      )}
    </div>
  );
}

function TierChips({ tiers }) {
  return (
    <div className="ly-chips">
      {tiers.map((t, i) => (
        <span key={t.tier_name} style={{ display: "contents" }}>
          {i > 0 && <span className="ly-chip-sep">›</span>}
          <span className="ly-chip" title={`from ${formatPoints(t.min_points)} points`}>{t.tier_name}</span>
        </span>
      ))}
    </div>
  );
}

function ProgramCard({ p, onJoin, busy }) {
  const top = p.tier_list[p.tier_list.length - 1];
  return (
    <div className="card ly-row" data-testid={`program-${p.program_id}`}>
      <div>
        <div>
          <strong>{p.program_name}</strong>{" "}
          <span className="muted">{p.company_name} · {Number(p.points_per_try)} point per TRY</span>
        </div>
        <TierChips tiers={p.tier_list} />
        <div className="muted small">
          {top.tier_name}: {formatMultiplier(top.bonus_multiplier)} points
          {top.perks.length > 0 && `, ${top.perks.join(", ").toLowerCase()}`}
          {" · "}1 point = {formatTRY(p.point_value)}
        </div>
      </div>
      <Button onClick={() => onJoin(p)} loading={busy}>Join</Button>
    </div>
  );
}

export default function LoyaltyPage() {
  const [memberships, setMemberships] = useState(null);
  const [programs, setPrograms] = useState(null);
  const [error, setError] = useState(null);
  const [joining, setJoining] = useState(null);
  const [notice, setNotice] = useState(null);

  const load = useCallback(async () => {
    try {
      const [m, p] = await Promise.all([api.get("/loyalty/memberships"), api.get("/loyalty/programs")]);
      setMemberships(m.items);
      setPrograms(p.items);
    } catch (e) {
      setError(e);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const join = async (p) => {
    setError(null);
    setNotice(null);
    setJoining(p.program_id);
    try {
      await api.post("/loyalty/memberships", { program_id: p.program_id });
      setNotice(`You joined ${p.program_name}. You start at the ${p.tier_list[0].tier_name} tier.`);
      await load();
    } catch (e) {
      setError(e);
    } finally {
      setJoining(null);
    }
  };

  if (!memberships && !error) return <Page title="Loyalty programs"><Spinner /></Page>;

  return (
    <Page title="Loyalty programs">
      <ErrorBanner error={error} onClose={() => setError(null)} />
      <Notice type="success">{notice}</Notice>

      <h2 className="ly-section-title">My memberships</h2>
      {memberships?.length ? (
        <div className="ly-grid">
          {memberships.map((m) => <MembershipCard key={m.membership_no} m={m} />)}
        </div>
      ) : (
        <div className="empty">You are not a member of any loyalty program yet. Join one below.</div>
      )}

      <h2 className="ly-section-title">Join a program</h2>
      {programs?.length ? (
        programs.map((p) => <ProgramCard key={p.program_id} p={p} onJoin={join} busy={joining === p.program_id} />)
      ) : (
        <div className="empty">There are no more programs to join.</div>
      )}
      <p className="muted small">
        Only programs of approved companies that you have not joined yet are listed. You start at the lowest tier;
        points are earned on every confirmed booking with the company and can pay part of your next booking.
      </p>
    </Page>
  );
}
