// /company/loyalty – company: programs (active toggle, tiers, perks), "New program" form with a
// tier editor, members per tier report and the members of one program. Wireframe: loyalty_company.png
import { useCallback, useEffect, useState } from "react";
import { api } from "../../api/client";
import { formatDate, formatTRY } from "../../api/format";
import Button from "../../components/Button";
import DataTable from "../../components/DataTable";
import ErrorBanner from "../../components/ErrorBanner";
import FormField from "../../components/FormField";
import Notice from "../../components/Notice";
import Page from "../../components/Page";
import Spinner from "../../components/Spinner";
import { formatMultiplier, formatPoints } from "./loyaltyFormat";
import "./loyalty.css";

// ------------------------------------------------------------------ one program

function AddPerk({ program, tierName, onDone, onError }) {
  const [perk, setPerk] = useState("");
  const [busy, setBusy] = useState(false);
  const add = async (e) => {
    e.preventDefault();
    if (!perk.trim()) return;
    setBusy(true);
    try {
      await api.post(`/company/loyalty/programs/${program.program_id}/perks`, { tier_name: tierName, perk: perk.trim() });
      setPerk("");
      await onDone();
    } catch (err) {
      onError(err);
    } finally {
      setBusy(false);
    }
  };
  return (
    <form className="ly-inline" onSubmit={add}>
      <input placeholder="New perk" value={perk} onChange={(e) => setPerk(e.target.value)} maxLength={80} aria-label={`new perk for ${tierName}`} />
      <Button type="submit" variant="secondary" loading={busy} disabled={!perk.trim()}>Add</Button>
    </form>
  );
}

function AddTier({ program, onDone, onError }) {
  const [t, setT] = useState({ tier_name: "", min_points: "", bonus_multiplier: "" });
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setT({ ...t, [k]: e.target.value });
  const add = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      await api.post(`/company/loyalty/programs/${program.program_id}/tiers`, {
        tier_name: t.tier_name.trim(), min_points: Number(t.min_points), bonus_multiplier: Number(t.bonus_multiplier),
      });
      setT({ tier_name: "", min_points: "", bonus_multiplier: "" });
      await onDone();
    } catch (err) {
      onError(err);
    } finally {
      setBusy(false);
    }
  };
  return (
    <form className="ly-inline" onSubmit={add} style={{ marginTop: "0.75rem" }}>
      <span className="small muted">Add a tier:</span>
      <input placeholder="Name" value={t.tier_name} onChange={set("tier_name")} maxLength={20} required />
      <input placeholder="Min. lifetime points" type="number" min="1" value={t.min_points} onChange={set("min_points")} required />
      <input placeholder="Multiplier" type="number" min="1" step="0.05" value={t.bonus_multiplier} onChange={set("bonus_multiplier")} required />
      <Button type="submit" variant="secondary" loading={busy}>Add tier</Button>
    </form>
  );
}

function ProgramCard({ program, reload, onShowMembers, onError }) {
  const [busy, setBusy] = useState(false);

  const toggle = async () => {
    setBusy(true);
    try {
      await api.patch(`/company/loyalty/programs/${program.program_id}`, { is_active: !program.is_active });
      await reload();
    } catch (e) {
      onError(e);
    } finally {
      setBusy(false);
    }
  };

  const removePerk = async (tierName, perk) => {
    try {
      await api.del(`/company/loyalty/programs/${program.program_id}/perks`, { tier_name: tierName, perk });
      await reload();
    } catch (e) {
      onError(e);
    }
  };

  const columns = [
    { key: "tier_name", label: "Tier" },
    { key: "min_points", label: "Minimum lifetime points", align: "right", render: (t) => formatPoints(t.min_points) },
    { key: "bonus_multiplier", label: "Point multiplier", align: "right", render: (t) => formatMultiplier(t.bonus_multiplier) },
    {
      key: "perks", label: "Perks",
      render: (t) => (
        <div>
          {t.perks.map((p) => (
            <span key={p} className="ly-perk">
              {p}
              <button type="button" title="Remove perk" aria-label={`remove ${p}`} onClick={() => removePerk(t.tier_name, p)}>×</button>
            </span>
          ))}
          <AddPerk program={program} tierName={t.tier_name} onDone={reload} onError={onError} />
        </div>
      ),
    },
  ];

  return (
    <div className="card" data-testid={`company-program-${program.program_id}`}>
      <div className="ly-card-head">
        <div>
          <h2 style={{ display: "inline", marginRight: "0.5rem" }}>{program.program_name}</h2>
          <span className={`ly-badge${program.is_active ? "" : " off"}`}>{program.is_active ? "Active" : "Inactive"}</span>
        </div>
        <div className="ly-inline">
          <Button variant="secondary" onClick={() => onShowMembers(program)}>Members ({program.member_count})</Button>
          <Button variant={program.is_active ? "danger" : "primary"} loading={busy} onClick={toggle}>
            {program.is_active ? "Deactivate" : "Activate"}
          </Button>
        </div>
      </div>
      <p className="muted small">
        {Number(program.points_per_try)} point per TRY · 1 point = {formatTRY(program.point_value)}
        {!program.is_active && " · inactive programs earn no points and are hidden from customers"}
      </p>
      <DataTable columns={columns} rows={program.tiers} rowKey="tier_name" empty="No tiers." />
      <AddTier program={program} onDone={reload} onError={onError} />
    </div>
  );
}

// ------------------------------------------------------------------ new program form

const emptyTier = (min = "") => ({ tier_name: "", min_points: min, bonus_multiplier: "1.00", perks: "" });

function NewProgramForm({ onCreated }) {
  const [form, setForm] = useState({ program_name: "", points_per_try: "1.0", point_value: "0.05" });
  const [tiers, setTiers] = useState([{ ...emptyTier(0), tier_name: "Bronze" }]);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const setField = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  const setTier = (i, k) => (e) => setTiers(tiers.map((t, j) => (j === i ? { ...t, [k]: e.target.value } : t)));

  const save = async (e) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const body = {
        program_name: form.program_name.trim(),
        points_per_try: Number(form.points_per_try),
        point_value: Number(form.point_value),
        tiers: tiers.map((t) => ({
          tier_name: t.tier_name.trim(),
          min_points: t.min_points === "" ? null : Number(t.min_points),
          bonus_multiplier: Number(t.bonus_multiplier),
          perks: t.perks.split(",").map((p) => p.trim()).filter(Boolean),
        })),
      };
      await api.post("/company/loyalty/programs", body);
      setForm({ program_name: "", points_per_try: "1.0", point_value: "0.05" });
      setTiers([{ ...emptyTier(0), tier_name: "Bronze" }]);
      await onCreated(body.program_name);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="card form" onSubmit={save}>
      <h2>Create a loyalty program</h2>
      <ErrorBanner error={error} onClose={() => setError(null)} />
      <div className="form-row">
        <FormField label="Program name" hint="shown to customers">
          <input value={form.program_name} onChange={setField("program_name")} maxLength={120} required />
        </FormField>
        <FormField label="Points per TRY" hint="points earned for each TRY paid">
          <input type="number" min="0.01" step="0.01" value={form.points_per_try} onChange={setField("points_per_try")} required />
        </FormField>
        <FormField label="Value of one point (TRY)" hint="discount for each redeemed point">
          <input type="number" min="0.0001" step="0.0001" value={form.point_value} onChange={setField("point_value")} required />
        </FormField>
      </div>

      <div>
        <div className="field-label" style={{ marginBottom: "0.4rem" }}>Tiers</div>
        <table className="ly-tier-editor">
          <thead>
            <tr><th>Tier</th><th>Minimum lifetime points</th><th>Point multiplier</th><th>Perks (comma separated)</th><th /></tr>
          </thead>
          <tbody>
            {tiers.map((t, i) => (
              <tr key={i}>
                <td><input aria-label={`tier ${i + 1} name`} value={t.tier_name} onChange={setTier(i, "tier_name")} maxLength={20} required /></td>
                <td><input aria-label={`tier ${i + 1} min points`} type="number" min="0" value={t.min_points} onChange={setTier(i, "min_points")} required /></td>
                <td><input aria-label={`tier ${i + 1} multiplier`} type="number" min="1" step="0.05" value={t.bonus_multiplier} onChange={setTier(i, "bonus_multiplier")} required /></td>
                <td><input aria-label={`tier ${i + 1} perks`} value={t.perks} onChange={setTier(i, "perks")} placeholder="e.g. Free seat selection" /></td>
                <td>
                  {tiers.length > 1 && (
                    <Button variant="link" onClick={() => setTiers(tiers.filter((_, j) => j !== i))}>Remove</Button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="muted small">
          Exactly one tier starts at 0 points. Higher tiers need more lifetime points and cannot have a lower multiplier.
          Members move up automatically when their lifetime points reach a tier.
        </p>
      </div>
      <div className="ly-inline">
        <Button variant="secondary" onClick={() => setTiers([...tiers, emptyTier()])}>+ Add tier</Button>
        <Button type="submit" loading={busy}>Save program</Button>
      </div>
    </form>
  );
}

// ------------------------------------------------------------------ page

const reportColumns = [
  { key: "program_name", label: "Program" },
  { key: "tier_name", label: "Tier" },
  { key: "members", label: "Members", align: "right" },
  { key: "outstanding_points", label: "Outstanding points", align: "right", render: (r) => formatPoints(r.outstanding_points) },
  { key: "points_earned", label: "Points earned", align: "right", render: (r) => formatPoints(r.points_earned) },
];

const memberColumns = [
  { key: "membership_no", label: "No.", align: "right" },
  { key: "customer_name", label: "Customer" },
  { key: "tier_name", label: "Tier" },
  { key: "points_balance", label: "Balance", align: "right", render: (r) => formatPoints(r.points_balance) },
  { key: "lifetime_points", label: "Lifetime", align: "right", render: (r) => formatPoints(r.lifetime_points) },
  { key: "enrollment_date", label: "Member since", render: (r) => formatDate(r.enrollment_date) },
];

export default function CompanyLoyaltyPage() {
  const [programs, setPrograms] = useState(null);
  const [report, setReport] = useState([]);
  const [members, setMembers] = useState(null);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  const load = useCallback(async () => {
    try {
      const [p, r] = await Promise.all([api.get("/company/loyalty"), api.get("/company/loyalty/report")]);
      setPrograms(p.items);
      setReport(r.items);
    } catch (e) {
      setError(e);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const showMembers = async (program) => {
    setError(null);
    try {
      setMembers(await api.get(`/company/loyalty/programs/${program.program_id}/members`));
    } catch (e) {
      setError(e);
    }
  };

  const onCreated = async (name) => {
    setNotice(`Program "${name}" created.`);
    await load();
  };

  if (!programs && !error) return <Page title="Loyalty program"><Spinner /></Page>;

  return (
    <Page title="Loyalty program">
      <ErrorBanner error={error} onClose={() => setError(null)} />
      <Notice type="success">{notice}</Notice>

      <h2 className="ly-section-title">My programs</h2>
      {programs?.length ? (
        programs.map((p) => (
          <ProgramCard key={p.program_id} program={p} reload={load} onShowMembers={showMembers}
                       onError={(e) => { setNotice(null); setError(e); }} />
        ))
      ) : (
        <div className="empty">You have no loyalty program yet. Create one below.</div>
      )}

      {members && (
        <>
          <h2 className="ly-section-title" id="members">Members of {members.program.program_name}</h2>
          <DataTable columns={memberColumns} rows={members.items} rowKey="membership_no" empty="No members yet." />
        </>
      )}

      <h2 className="ly-section-title">Members per tier</h2>
      <DataTable columns={reportColumns} rows={report} rowKey={null} empty="No members yet." />

      <div style={{ marginTop: "1.5rem" }}>
        <NewProgramForm onCreated={onCreated} />
      </div>
    </Page>
  );
}
