import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../../api/client";
import Button from "../../components/Button";
import ErrorBanner from "../../components/ErrorBanner";
import FormField from "../../components/FormField";
import Page from "../../components/Page";
import Spinner from "../../components/Spinner";
import { CLASS_LABEL, TYPE_LABEL } from "./ui";
import useLoad from "./useLoad";
import "./d.css";

const MESSAGES = { VEHICLE_BUSY: "This vehicle already runs another trip at that time. Choose another vehicle or time." };

export default function NewTripPage() {
  const navigate = useNavigate();
  const routes = useLoad("/company/routes");
  const vehicles = useLoad("/company/vehicles");
  const policies = useLoad("/company/policies");
  const [f, setF] = useState({ trip_code: "", route_id: "", vehicle_id: "", policy_id: "", departure_time: "", arrival_time: "" });
  const [fares, setFares] = useState({});
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const vehicle = (vehicles.data?.items ?? []).find((v) => String(v.vehicle_id) === String(f.vehicle_id));
  const classes = vehicle ? ["economy", "business", "first"].filter((c) => vehicle[`${c}_seats`] > 0) : [];
  useEffect(() => {
    setFares(Object.fromEntries(classes.map((c) => [c, { enabled: true, price: "", baggage_allowance: c === "economy" ? 20 : 30 }])));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [f.vehicle_id]);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const r = await api.post("/company/trips", {
        ...f, route_id: Number(f.route_id), vehicle_id: Number(f.vehicle_id), policy_id: Number(f.policy_id),
        fares: Object.entries(fares).filter(([, v]) => v.enabled)
          .map(([c, v]) => ({ fare_class: c, price: Number(v.price), baggage_allowance: Number(v.baggage_allowance || 0) })),
      });
      navigate(`/company/trips/${r.trip_id}?new=1`);
    } catch (err) {
      setError(MESSAGES[err.code] ? { message: MESSAGES[err.code] } : err);
    } finally {
      setBusy(false);
    }
  };

  if (routes.loading || vehicles.loading || policies.loading) return <Spinner />;
  const missing = [["routes", routes, "/company/routes"], ["vehicles", vehicles, "/company/vehicles"], ["cancellation policies", policies, "/company/policies"]]
    .filter(([, l]) => (l.data?.items ?? []).length === 0);

  return (
    <Page title="New trip">
      <ErrorBanner error={routes.error || vehicles.error || policies.error} />
      {missing.length > 0 && (
        <div className="banner banner-warning">
          <span>Before creating a trip you need {missing.map(([n, , to], i) => <span key={n}>{i > 0 && ", "}<Link to={to}>{n}</Link></span>)}.</span>
        </div>
      )}
      <form className="card form" onSubmit={submit}>
        <ErrorBanner error={error} />
        <div className="form-row">
          <FormField label="Trip code" hint="Shown to customers, e.g. AB-105"><input value={f.trip_code} onChange={set("trip_code")} /></FormField>
          <FormField label="Route">
            <select value={f.route_id} onChange={set("route_id")}>
              <option value="">Choose a route</option>
              {(routes.data?.items ?? []).map((r) => <option key={r.route_id} value={r.route_id}>{r.route_name}</option>)}
            </select>
          </FormField>
          <FormField label="Vehicle">
            <select value={f.vehicle_id} onChange={set("vehicle_id")}>
              <option value="">Choose a vehicle</option>
              {(vehicles.data?.items ?? []).map((v) => <option key={v.vehicle_id} value={v.vehicle_id}>{v.model} – {TYPE_LABEL[v.type]} {v.identifier}</option>)}
            </select>
          </FormField>
          <FormField label="Cancellation policy">
            <select value={f.policy_id} onChange={set("policy_id")}>
              <option value="">Choose a policy</option>
              {(policies.data?.items ?? []).map((p) => <option key={p.policy_id} value={p.policy_id}>{p.policy_name}</option>)}
            </select>
          </FormField>
        </div>
        <div className="form-row">
          <FormField label="Departure"><input type="datetime-local" value={f.departure_time} onChange={set("departure_time")} /></FormField>
          <FormField label="Arrival"><input type="datetime-local" value={f.arrival_time} onChange={set("arrival_time")} /></FormField>
        </div>
        <div>
          <div className="field-label" style={{ marginBottom: "0.4rem" }}>Fares</div>
          {!vehicle ? <p className="muted small">Choose a vehicle – one fare can be set for each seat class it has.</p> : (
            <div className="d-list">
              {classes.map((c) => (
                <div className="d-item" key={c}>
                  <div className="d-row">
                    <label className="field" style={{ alignSelf: "center", flex: "0 0 150px" }}>
                      <span><input type="checkbox" checked={!!fares[c]?.enabled} style={{ width: "auto", marginRight: 6 }}
                        onChange={(e) => setFares({ ...fares, [c]: { ...fares[c], enabled: e.target.checked } })} />
                        {CLASS_LABEL[c]} ({vehicle[`${c}_seats`]} seats)</span>
                    </label>
                    <FormField label="Price (TRY)"><input type="number" min="1" step="0.01" disabled={!fares[c]?.enabled} value={fares[c]?.price ?? ""}
                      onChange={(e) => setFares({ ...fares, [c]: { ...fares[c], price: e.target.value } })} /></FormField>
                    <FormField label="Baggage (kg)"><input type="number" min="0" disabled={!fares[c]?.enabled} value={fares[c]?.baggage_allowance ?? ""}
                      onChange={(e) => setFares({ ...fares, [c]: { ...fares[c], baggage_allowance: e.target.value } })} /></FormField>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
        <div style={{ display: "flex", gap: "0.5rem" }}>
          <Button type="submit" loading={busy} disabled={missing.length > 0}>Create trip</Button>
          <Button variant="secondary" onClick={() => navigate("/company/trips")}>Cancel</Button>
        </div>
      </form>
    </Page>
  );
}
