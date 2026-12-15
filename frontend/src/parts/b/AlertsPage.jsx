import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../../api/client";
import { formatDate, formatTRY, toISODate } from "../../api/format";
import Button from "../../components/Button";
import ConfirmDialog from "../../components/ConfirmDialog";
import DataTable from "../../components/DataTable";
import ErrorBanner from "../../components/ErrorBanner";
import FormField from "../../components/FormField";
import Notice from "../../components/Notice";
import Page from "../../components/Page";
import Spinner from "../../components/Spinner";
import CitySelect from "./CitySelect";
import { TRANSPORT_LABELS } from "./helpers";
import useApi from "./useApi";
import "./b.css";

const EMPTY = { origin_city: "", destination_city: "", start_date: "", end_date: "", transport_type: "", max_price: "" };

export default function AlertsPage() {
  const [params] = useSearchParams();       // an empty search result links here with the fields filled in
  const [form, setForm] = useState(() => Object.fromEntries(Object.keys(EMPTY).map((k) => [k, params.get(k) ?? ""])));
  const [error, setError] = useState(null);
  const [created, setCreated] = useState(null);
  const [busy, setBusy] = useState(false);
  const [closing, setClosing] = useState(null);             // alert in the confirmation dialog

  const alerts = useApi("/alerts");
  const cities = useApi("/cities");
  const cityList = cities.data?.items ?? [];
  const today = toISODate(new Date());
  const set = (name) => (e) => setForm({ ...form, [name]: e.target.value });
  const setCity = (name) => (city) => setForm({ ...form, [name]: city });

  const submit = async (e) => {
    e.preventDefault();
    setError(null);
    setCreated(null);
    setBusy(true);
    try {
      setCreated(await api.post("/alerts", form));
      setForm(EMPTY);
      alerts.reload();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  const deactivate = async () => {
    setError(null);
    setBusy(true);
    try {
      await api.del(`/alerts/${closing.alert_id}`);
      alerts.reload();
    } catch (err) {
      setError(err);
    } finally {
      setClosing(null);
      setBusy(false);
    }
  };

  return (
    <Page title="Price alerts">
      <ErrorBanner error={error} onClose={() => setError(null)} />
      {created && (created.matched
        ? <Notice type="success"><span>A matching trip is already on sale. See <Link to="/notifications">your notifications</Link>.</span></Notice>
        : <Notice type="success">Alert created. We will notify you once when a matching trip is on sale.</Notice>)}

      <form className="card form" onSubmit={submit}>
        <h2>New alert</h2>
        <ErrorBanner error={cities.error} />
        <div className="form-row">
          <FormField label="From">
            <CitySelect cities={cityList} value={form.origin_city} onChange={setCity("origin_city")} />
          </FormField>
          <FormField label="To">
            <CitySelect cities={cityList} value={form.destination_city} onChange={setCity("destination_city")} />
          </FormField>
          <FormField label="Travel from">
            <input type="date" value={form.start_date} onChange={set("start_date")} required />
          </FormField>
          <FormField label="Travel until">
            <input type="date" min={form.start_date > today ? form.start_date : today} value={form.end_date} onChange={set("end_date")} required />
          </FormField>
          <FormField label="Transportation type">
            <select value={form.transport_type} onChange={set("transport_type")}>
              <option value="">Any</option>
              {Object.entries(TRANSPORT_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </FormField>
          <FormField label="Max. price (TRY)">
            <input type="number" min="1" step="any" value={form.max_price} onChange={set("max_price")} required />
          </FormField>
        </div>
        <div className="b-submit"><Button type="submit" loading={busy && !closing}>Create alert</Button></div>
      </form>

      <h2>My alerts</h2>
      {alerts.loading && <Spinner />}
      <ErrorBanner error={alerts.error} />
      {alerts.data && (
        <DataTable rows={alerts.data.items} rowKey="alert_id" empty="You have no price alerts yet." columns={[
          { key: "route", label: "Route", render: (a) => `${a.origin_city} → ${a.destination_city}` },
          { key: "dates", label: "Travel dates", render: (a) => `${formatDate(a.start_date)} – ${formatDate(a.end_date)}` },
          { key: "transport_type", label: "Type", render: (a) => TRANSPORT_LABELS[a.transport_type] ?? "Any" },
          { key: "max_price", label: "Max. price", align: "right", render: (a) => formatTRY(a.max_price) },
          { key: "is_active", label: "Status", render: (a) => (a.is_active
            ? <span className="b-chip b-chip-success">Active</span> : <span className="b-chip">Inactive</span>) },
          { key: "actions", label: "", align: "right", render: (a) => a.is_active && (
            <Button variant="link" onClick={() => setClosing(a)}>Deactivate</Button>) },
        ]} />
      )}
      <p className="muted small">An alert becomes inactive after it has notified you once.</p>

      <ConfirmDialog open={closing !== null} title="Deactivate this alert?" confirmLabel="Deactivate" danger busy={busy}
        message={closing && `You will no longer be notified about ${closing.origin_city} → ${closing.destination_city}.`}
        onConfirm={deactivate} onCancel={() => setClosing(null)} />
    </Page>
  );
}
