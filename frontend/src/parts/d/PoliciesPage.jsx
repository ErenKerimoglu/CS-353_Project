import { useState } from "react";
import { api } from "../../api/client";
import Button from "../../components/Button";
import ErrorBanner from "../../components/ErrorBanner";
import FormField from "../../components/FormField";
import Notice from "../../components/Notice";
import Page from "../../components/Page";
import Spinner from "../../components/Spinner";
import { money } from "./ui";
import useLoad from "./useLoad";
import "./d.css";

export const ruleText = (r) =>
  `${r.min_hours_before} h or more before departure: ${Number(r.refund_percentage)} % refund${Number(r.cancellation_fee) ? `, fee ${money(r.cancellation_fee)}` : ""}`;

function NewPolicy({ onCreated }) {
  const EMPTY = { policy_name: "", description: "", rules: [{ min_hours_before: 24, refund_percentage: 100, cancellation_fee: 0 }] };
  const [f, setF] = useState(EMPTY);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const setRule = (i, k, v) => setF({ ...f, rules: f.rules.map((r, j) => (j === i ? { ...r, [k]: v } : r)) });

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.post("/company/policies", { ...f, rules: f.rules.map((r) => ({
        min_hours_before: Number(r.min_hours_before), refund_percentage: Number(r.refund_percentage),
        cancellation_fee: Number(r.cancellation_fee || 0) })) });
      onCreated(`Policy "${f.policy_name}" has been created.`);
      setF(EMPTY);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="card form" onSubmit={submit}>
      <h2>New cancellation policy</h2>
      <ErrorBanner error={error} />
      <div className="form-row">
        <FormField label="Name"><input value={f.policy_name} onChange={(e) => setF({ ...f, policy_name: e.target.value })} placeholder="Flexible" /></FormField>
        <FormField label="Description"><input value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></FormField>
      </div>
      <div className="field-label">Refund rules</div>
      <div className="d-list">
        {f.rules.map((r, i) => (
          <div className="d-item" key={i}>
            <div className="d-row">
              <FormField label="At least … hours before"><input type="number" min="0" value={r.min_hours_before} onChange={(e) => setRule(i, "min_hours_before", e.target.value)} /></FormField>
              <FormField label="Refund %"><input type="number" min="0" max="100" value={r.refund_percentage} onChange={(e) => setRule(i, "refund_percentage", e.target.value)} /></FormField>
              <FormField label="Fee (TRY)"><input type="number" min="0" value={r.cancellation_fee} onChange={(e) => setRule(i, "cancellation_fee", e.target.value)} /></FormField>
            </div>
            <Button variant="link" disabled={f.rules.length === 1} onClick={() => setF({ ...f, rules: f.rules.filter((_, j) => j !== i) })}>Remove</Button>
          </div>
        ))}
      </div>
      <div><Button variant="secondary" onClick={() => setF({ ...f, rules: [...f.rules, { min_hours_before: "", refund_percentage: "", cancellation_fee: 0 }] })}>+ Add a rule</Button></div>
      <p className="muted small">When a customer cancels, the rule with the largest number of hours that still fits is used. Cancelling later than every rule gives no refund.</p>
      <div><Button type="submit" loading={busy}>Create policy</Button></div>
    </form>
  );
}

export default function PoliciesPage() {
  const { data, error, loading, reload } = useLoad("/company/policies");
  const [msg, setMsg] = useState(null);
  return (
    <Page title="Cancellation policies">
      <p className="muted">A policy cannot be edited after it is created, because past refunds refer to its rules. Create a new one instead.</p>
      <Notice type="success">{msg}</Notice>
      <ErrorBanner error={error} />
      {loading ? <Spinner /> : (data?.items ?? []).length === 0 ? <div className="empty">No policies yet.</div> : (
        <div className="d-cards">
          {data.items.map((p) => (
            <div className="card" key={p.policy_id} style={{ margin: 0 }}>
              <h2>{p.policy_name}</h2>
              {p.description && <p className="muted small">{p.description}</p>}
              <ul className="small">{p.rules.map((r) => <li key={r.rule_no}>{ruleText(r)}</li>)}</ul>
              <div className="muted small">Used by {p.trip_count} trip{p.trip_count === 1 ? "" : "s"}</div>
            </div>
          ))}
        </div>
      )}
      <NewPolicy onCreated={(m) => { setMsg(m); reload(); }} />
    </Page>
  );
}
