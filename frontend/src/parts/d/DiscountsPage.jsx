import { useState } from "react";
import { api } from "../../api/client";
import { formatDate, toISODate } from "../../api/format";
import Button from "../../components/Button";
import ConfirmDialog from "../../components/ConfirmDialog";
import DataTable from "../../components/DataTable";
import ErrorBanner from "../../components/ErrorBanner";
import FormField from "../../components/FormField";
import Notice from "../../components/Notice";
import Page from "../../components/Page";
import Spinner from "../../components/Spinner";
import { money } from "./ui";
import useLoad from "./useLoad";
import "./d.css";

function NewDiscount({ onCreated }) {
  const today = toISODate(new Date());
  const EMPTY = { code: "", discount_type: "percent", discount_value: "", valid_from: today, valid_until: "", min_purchase: 0, usage_limit: "" };
  const [f, setF] = useState(EMPTY);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const r = await api.post("/company/discounts", { ...f, discount_value: Number(f.discount_value),
        min_purchase: Number(f.min_purchase || 0), usage_limit: f.usage_limit ? Number(f.usage_limit) : null });
      onCreated(`Discount code ${r.code} has been created.`);
      setF(EMPTY);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="card form" onSubmit={submit}>
      <h2>New discount code</h2>
      <ErrorBanner error={error} />
      <div className="form-row">
        <FormField label="Code"><input value={f.code} onChange={(e) => setF({ ...f, code: e.target.value.toUpperCase() })} placeholder="WINTER20" /></FormField>
        <FormField label="Type">
          <select value={f.discount_type} onChange={set("discount_type")}><option value="percent">Percentage</option><option value="fixed">Fixed amount (TRY)</option></select>
        </FormField>
        <FormField label={f.discount_type === "percent" ? "Discount %" : "Discount (TRY)"}><input type="number" min="0.01" step="0.01" value={f.discount_value} onChange={set("discount_value")} /></FormField>
      </div>
      <div className="form-row">
        <FormField label="Valid from"><input type="date" value={f.valid_from} onChange={set("valid_from")} /></FormField>
        <FormField label="Valid until"><input type="date" value={f.valid_until} onChange={set("valid_until")} /></FormField>
        <FormField label="Minimum purchase (TRY)"><input type="number" min="0" value={f.min_purchase} onChange={set("min_purchase")} /></FormField>
        <FormField label="Usage limit" hint="Empty = unlimited"><input type="number" min="1" value={f.usage_limit} onChange={set("usage_limit")} /></FormField>
      </div>
      <div><Button type="submit" loading={busy}>Create code</Button></div>
    </form>
  );
}

export default function DiscountsPage() {
  const { data, error, loading, reload } = useLoad("/company/discounts");
  const [msg, setMsg] = useState(null);
  const [target, setTarget] = useState(null);
  const [busy, setBusy] = useState(false);
  const [dlgError, setDlgError] = useState(null);

  const remove = async () => {
    setBusy(true);
    setDlgError(null);
    try {
      const r = await api.del(`/company/discounts/${target.discount_id}`);
      setMsg(r.action === "deleted" ? `${target.code} has been deleted.` : `${target.code} was already used, so it has been ended instead of deleted.`);
      setTarget(null);
      reload();
    } catch (err) {
      setDlgError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Page title="Discount codes">
      <Notice type="success">{msg}</Notice>
      <ErrorBanner error={error} />
      {loading ? <Spinner /> : (
        <DataTable rows={data?.items ?? []} rowKey="discount_id" empty="No discount codes yet."
          columns={[
            { key: "code", label: "Code", render: (d) => <b>{d.code}</b> },
            { key: "value", label: "Discount", render: (d) => (d.discount_type === "percent" ? `${Number(d.discount_value)} %` : money(d.discount_value)) },
            { key: "valid", label: "Valid", render: (d) => `${formatDate(d.valid_from)} – ${formatDate(d.valid_until)}` },
            { key: "min_purchase", label: "Min. purchase", align: "right", render: (d) => money(d.min_purchase) },
            { key: "used", label: "Used", align: "right", render: (d) => `${d.times_used}${d.usage_limit ? ` / ${d.usage_limit}` : ""}` },
            { key: "status", label: "Status", render: (d) => <span className={`d-chip ${d.status}`}>{d.status}</span> },
            { key: "act", label: "", align: "right", render: (d) => d.status !== "expired" &&
              <Button variant="secondary" onClick={() => { setDlgError(null); setTarget(d); }}>{d.times_used > 0 ? "End" : "Delete"}</Button> },
          ]} />
      )}
      <NewDiscount onCreated={(m) => { setMsg(m); reload(); }} />
      <ConfirmDialog open={!!target} busy={busy} danger title={`${target?.times_used > 0 ? "End" : "Delete"} ${target?.code}?`}
        message={target?.times_used > 0 ? "The code has been used, so it is kept for the bookings that used it but can no longer be applied."
          : "The code is removed."} confirmLabel={target?.times_used > 0 ? "End code" : "Delete code"}
        onConfirm={remove} onCancel={() => setTarget(null)}>
        <ErrorBanner error={dlgError} />
      </ConfirmDialog>
    </Page>
  );
}
