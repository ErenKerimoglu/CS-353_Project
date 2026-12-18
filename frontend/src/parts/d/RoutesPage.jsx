import { useState } from "react";
import { api } from "../../api/client";
import Button from "../../components/Button";
import DataTable from "../../components/DataTable";
import ErrorBanner from "../../components/ErrorBanner";
import FormField from "../../components/FormField";
import Notice from "../../components/Notice";
import Page from "../../components/Page";
import Spinner from "../../components/Spinner";
import useLoad from "./useLoad";
import "./d.css";

const TYPE = { bus_terminal: "Bus terminal", train_station: "Train station", airport: "Airport" };
const stationLabel = (s) => `${s.city} – ${s.station_name} (${s.station_code})`;

function StationSelect({ stations, value, onChange, label }) {
  return (
    <FormField label={label}>
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">Choose a station</option>
        {stations.map((s) => <option key={s.station_id} value={s.station_id}>{stationLabel(s)}</option>)}
      </select>
    </FormField>
  );
}

function NewStation({ onCreated }) {
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ station_name: "", station_code: "", station_type: "bus_terminal", city: "", country: "Turkey" });
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      const s = await api.post("/company/stations", f);
      onCreated(s);
      setOpen(false);
      setF({ ...f, station_name: "", station_code: "", city: "" });
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  if (!open) return <Button variant="link" onClick={() => setOpen(true)}>+ The station is not in the list – add a new station</Button>;
  return (
    <div className="card">
      <h2>New station</h2>
      <ErrorBanner error={error} />
      <div className="form-row">
        <FormField label="Name"><input value={f.station_name} onChange={set("station_name")} placeholder="Bursa Terminal" /></FormField>
        <FormField label="Code"><input value={f.station_code} onChange={set("station_code")} placeholder="BUR-B" maxLength={10} /></FormField>
        <FormField label="Type">
          <select value={f.station_type} onChange={set("station_type")}>
            {Object.entries(TYPE).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </FormField>
        <FormField label="City"><input value={f.city} onChange={set("city")} /></FormField>
        <FormField label="Country"><input value={f.country} onChange={set("country")} /></FormField>
      </div>
      <div className="a-actions" style={{ display: "flex", gap: "0.5rem" }}>
        <Button onClick={save} loading={busy}>Add station</Button>
        <Button variant="secondary" onClick={() => setOpen(false)}>Close</Button>
      </div>
    </div>
  );
}

function NewRoute({ stations, onCreated, onStation }) {
  const EMPTY = { route_name: "", origin_station_id: "", destination_station_id: "", distance_km: "", stops: [] };
  const [f, setF] = useState(EMPTY);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const setStop = (i, k, v) => setF({ ...f, stops: f.stops.map((s, j) => (j === i ? { ...s, [k]: v } : s)) });
  const move = (i, d) => {
    const stops = [...f.stops];
    [stops[i], stops[i + d]] = [stops[i + d], stops[i]];
    setF({ ...f, stops });
  };

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.post("/company/routes", {
        route_name: f.route_name, origin_station_id: Number(f.origin_station_id),
        destination_station_id: Number(f.destination_station_id), distance_km: f.distance_km || null,
        stops: f.stops.map((s) => ({ station_id: Number(s.station_id), minutes_from_origin: Number(s.minutes_from_origin) })),
      });
      onCreated(`Route "${f.route_name}" has been created.`);
      setF(EMPTY);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="card form" onSubmit={submit}>
      <h2>New route</h2>
      <ErrorBanner error={error} />
      <div className="form-row">
        <FormField label="Route name"><input value={f.route_name} onChange={(e) => setF({ ...f, route_name: e.target.value })} placeholder="Ankara - Izmir (bus)" /></FormField>
        <FormField label="Distance (km)"><input type="number" min="1" value={f.distance_km} onChange={(e) => setF({ ...f, distance_km: e.target.value })} /></FormField>
      </div>
      <div className="form-row">
        <StationSelect label="From" stations={stations} value={f.origin_station_id} onChange={(v) => setF({ ...f, origin_station_id: v })} />
        <StationSelect label="To" stations={stations} value={f.destination_station_id} onChange={(v) => setF({ ...f, destination_station_id: v })} />
      </div>
      <div>
        <div className="field-label" style={{ marginBottom: "0.4rem" }}>Intermediate stops (in travel order)</div>
        <div className="d-list">
          {f.stops.map((s, i) => (
            <div className="d-item" key={i}>
              <div className="d-row">
                <StationSelect label={`Stop ${i + 1}`} stations={stations} value={s.station_id} onChange={(v) => setStop(i, "station_id", v)} />
                <FormField label="Minutes after departure"><input type="number" min="1" value={s.minutes_from_origin} onChange={(e) => setStop(i, "minutes_from_origin", e.target.value)} /></FormField>
              </div>
              <div className="d-row">
                <Button variant="secondary" disabled={i === 0} onClick={() => move(i, -1)} aria-label="up">↑</Button>
                <Button variant="secondary" disabled={i === f.stops.length - 1} onClick={() => move(i, 1)} aria-label="down">↓</Button>
                <Button variant="link" onClick={() => setF({ ...f, stops: f.stops.filter((_, j) => j !== i) })}>Remove</Button>
              </div>
            </div>
          ))}
        </div>
        <Button variant="secondary" onClick={() => setF({ ...f, stops: [...f.stops, { station_id: "", minutes_from_origin: "" }] })}>+ Add a stop</Button>
      </div>
      <NewStation onCreated={onStation} />
      <div><Button type="submit" loading={busy}>Create route</Button></div>
    </form>
  );
}

function RouteStops({ route }) {
  const { data, loading } = useLoad(`/company/routes/${route.route_id}`);
  if (loading || !data) return <Spinner />;
  return (
    <div className="muted small">
      {[data.origin_station, ...data.stops.map((s) => `${s.station_name} (+${s.minutes_from_origin} min)`), data.destination_station].join(" → ")}
    </div>
  );
}

export default function RoutesPage() {
  const routes = useLoad("/company/routes");
  const stations = useLoad("/stations");
  const [msg, setMsg] = useState(null);
  const [openId, setOpenId] = useState(null);

  return (
    <Page title="Routes">
      <Notice type="success">{msg}</Notice>
      <ErrorBanner error={routes.error || stations.error} />
      {routes.loading ? <Spinner /> : (
        <DataTable rows={routes.data?.items ?? []} rowKey="route_id" empty="No routes yet – create your first route below."
          onRowClick={(r) => setOpenId(openId === r.route_id ? null : r.route_id)}
          columns={[
            { key: "route_name", label: "Route", render: (r) => <><b>{r.route_name}</b>{openId === r.route_id && <RouteStops route={r} />}</> },
            { key: "cities", label: "From → To", render: (r) => `${r.origin_city} → ${r.destination_city}` },
            { key: "stop_count", label: "Stops", align: "right" },
            { key: "distance_km", label: "Distance", align: "right", render: (r) => (r.distance_km ? `${r.distance_km} km` : "–") },
            { key: "trip_count", label: "Trips", align: "right" },
          ]} />
      )}
      <p className="muted small">Click a route to see its stops. Stops can only be changed while a route has no trips.</p>
      {stations.data && (
        <NewRoute stations={stations.data.items} onStation={() => stations.reload()}
          onCreated={(m) => { setMsg(m); routes.reload(); }} />
      )}
    </Page>
  );
}
