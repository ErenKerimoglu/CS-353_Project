import { useMemo, useState } from "react";
import { api } from "../../api/client";
import Button from "../../components/Button";
import DataTable from "../../components/DataTable";
import ErrorBanner from "../../components/ErrorBanner";
import FormField from "../../components/FormField";
import Notice from "../../components/Notice";
import Page from "../../components/Page";
import Spinner from "../../components/Spinner";
import { CLASS_LABEL, TYPE_LABEL } from "./ui";
import useLoad from "./useLoad";
import "./d.css";

const PRESETS = {
  bus: [{ seat_class: "economy", from_row: 1, to_row: 10, letters: "ABCD" }],
  train: [{ seat_class: "business", from_row: 1, to_row: 2, letters: "ABC" }, { seat_class: "economy", from_row: 3, to_row: 12, letters: "ABCD" }],
  aircraft: [{ seat_class: "business", from_row: 1, to_row: 3, letters: "ACDF" }, { seat_class: "economy", from_row: 4, to_row: 25, letters: "ABCDEF" }],
};

/** Same rule as the server: first/last letter window, 2nd and 5th of six middle, others aisle. */
function previewRows(blocks) {
  const rows = [];
  for (const b of blocks) {
    const letters = String(b.letters || "").toUpperCase();
    for (let r = Number(b.from_row); r <= Number(b.to_row) && r - Number(b.from_row) < 200; r++) {
      rows.push({ no: r, cls: b.seat_class, letters: [...letters] });
    }
  }
  return rows.sort((a, b) => a.no - b.no);
}

function SeatPreview({ blocks }) {
  const rows = previewRows(blocks);
  const total = rows.reduce((n, r) => n + r.letters.length, 0);
  if (!total) return <p className="muted small">Add a seat block to see the layout.</p>;
  return (
    <div>
      <div className="d-seatgrid">
        {rows.map((r) => {
          const half = Math.ceil(r.letters.length / 2);
          return (
            <div className="d-seatrow" key={r.no}>
              <span className="rowno">{r.no}</span>
              {r.letters.map((l, i) => (
                <span key={l} style={{ display: "contents" }}>
                  {i === half && <span className="d-aisle" />}
                  <span className={`d-seat ${r.cls}`} title={`${r.no}${l} · ${r.cls}`}>{r.no}{l}</span>
                </span>
              ))}
            </div>
          );
        })}
      </div>
      <div className="d-legend"><span>{total} seats</span><span>Blue = business</span><span>Orange = first</span></div>
    </div>
  );
}

function NewVehicle({ onCreated }) {
  const EMPTY = { type: "bus", model: "", manufacture_year: "", plate_number: "", bus_class: "standard", train_code: "",
    wagon_count: "", tail_number: "", aircraft_type: "", amenities: [], seat_blocks: PRESETS.bus };
  const [f, setF] = useState(EMPTY);
  const [amenity, setAmenity] = useState("");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const setBlock = (i, k, v) => setF({ ...f, seat_blocks: f.seat_blocks.map((b, j) => (j === i ? { ...b, [k]: v } : b)) });
  const blocks = useMemo(() => f.seat_blocks, [f.seat_blocks]);

  const addAmenity = () => {
    const a = amenity.trim();
    if (a && !f.amenities.some((x) => x.toLowerCase() === a.toLowerCase())) setF({ ...f, amenities: [...f.amenities, a] });
    setAmenity("");
  };

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const r = await api.post("/company/vehicles", {
        ...f, manufacture_year: f.manufacture_year || null, wagon_count: f.wagon_count || null,
        seat_blocks: f.seat_blocks.map((b) => ({ ...b, from_row: Number(b.from_row), to_row: Number(b.to_row) })),
      });
      onCreated(`${f.model} has been added with ${r.seats} seats.`);
      setF(EMPTY);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="card form" onSubmit={submit}>
      <h2>New vehicle</h2>
      <ErrorBanner error={error} />
      <div className="form-row">
        <FormField label="Type">
          <select value={f.type} onChange={(e) => setF({ ...f, type: e.target.value, seat_blocks: PRESETS[e.target.value] })}>
            {Object.entries(TYPE_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </FormField>
        <FormField label="Model"><input value={f.model} onChange={set("model")} placeholder="Mercedes Travego" /></FormField>
        <FormField label="Year built"><input type="number" value={f.manufacture_year} onChange={set("manufacture_year")} /></FormField>
        {f.type === "bus" && <>
          <FormField label="Plate number"><input value={f.plate_number} onChange={set("plate_number")} placeholder="06 ABC 123" /></FormField>
          <FormField label="Bus class">
            <select value={f.bus_class} onChange={set("bus_class")}><option value="standard">Standard</option><option value="premium">Premium</option></select>
          </FormField>
        </>}
        {f.type === "train" && <>
          <FormField label="Train code"><input value={f.train_code} onChange={set("train_code")} placeholder="YHT-02" /></FormField>
          <FormField label="Wagons"><input type="number" min="1" value={f.wagon_count} onChange={set("wagon_count")} /></FormField>
        </>}
        {f.type === "aircraft" && <>
          <FormField label="Tail number"><input value={f.tail_number} onChange={set("tail_number")} placeholder="TC-ABC" /></FormField>
          <FormField label="Aircraft type"><input value={f.aircraft_type} onChange={set("aircraft_type")} placeholder="Airbus A320" /></FormField>
        </>}
      </div>
      <div>
        <div className="field-label">Amenities</div>
        <div className="d-tags" style={{ margin: "0.4rem 0" }}>
          {f.amenities.map((a) => (
            <span className="d-tag" key={a}>{a}<button type="button" aria-label={`remove ${a}`}
              onClick={() => setF({ ...f, amenities: f.amenities.filter((x) => x !== a) })}>×</button></span>
          ))}
        </div>
        <div className="d-row">
          <FormField label=""><input value={amenity} onChange={(e) => setAmenity(e.target.value)} placeholder="Wi-Fi"
            onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); addAmenity(); } }} /></FormField>
          <Button variant="secondary" onClick={addAmenity}>Add amenity</Button>
        </div>
      </div>
      <div className="d-split">
        <div>
          <div className="field-label" style={{ marginBottom: "0.4rem" }}>Seat blocks</div>
          <div className="d-list">
            {f.seat_blocks.map((b, i) => (
              <div className="d-item" key={i}>
                <div className="d-row">
                  <FormField label="Class">
                    <select value={b.seat_class} onChange={(e) => setBlock(i, "seat_class", e.target.value)}>
                      {Object.entries(CLASS_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                    </select>
                  </FormField>
                  <FormField label="Rows from"><input type="number" min="1" value={b.from_row} onChange={(e) => setBlock(i, "from_row", e.target.value)} /></FormField>
                  <FormField label="to"><input type="number" min="1" value={b.to_row} onChange={(e) => setBlock(i, "to_row", e.target.value)} /></FormField>
                  <FormField label="Seat letters"><input value={b.letters} onChange={(e) => setBlock(i, "letters", e.target.value.toUpperCase())} /></FormField>
                </div>
                <Button variant="link" onClick={() => setF({ ...f, seat_blocks: f.seat_blocks.filter((_, j) => j !== i) })}>Remove</Button>
              </div>
            ))}
          </div>
          <Button variant="secondary" onClick={() => {
            const last = Math.max(0, ...f.seat_blocks.map((b) => Number(b.to_row) || 0));
            setF({ ...f, seat_blocks: [...f.seat_blocks, { seat_class: "economy", from_row: last + 1, to_row: last + 5, letters: "ABCD" }] });
          }}>+ Add a block</Button>
          <p className="muted small">Seats are numbered row + letter (1A, 1B…). The first and last letter of a row are window seats.</p>
        </div>
        <div>
          <div className="field-label" style={{ marginBottom: "0.4rem" }}>Preview</div>
          <SeatPreview blocks={blocks} />
        </div>
      </div>
      <div><Button type="submit" loading={busy}>Add vehicle</Button></div>
    </form>
  );
}

export default function VehiclesPage() {
  const { data, error, loading, reload } = useLoad("/company/vehicles");
  const [msg, setMsg] = useState(null);
  return (
    <Page title="Vehicles">
      <Notice type="success">{msg}</Notice>
      <ErrorBanner error={error} />
      {loading ? <Spinner /> : (
        <DataTable rows={data?.items ?? []} rowKey="vehicle_id" empty="No vehicles yet."
          columns={[
            { key: "model", label: "Vehicle", render: (v) => <><b>{v.model}</b><div className="muted small">{TYPE_LABEL[v.type]} · {v.identifier}{v.manufacture_year ? ` · ${v.manufacture_year}` : ""}</div></> },
            { key: "seats", label: "Seats", render: (v) => ["economy", "business", "first"].filter((c) => v[`${c}_seats`] > 0).map((c) => `${v[`${c}_seats`]} ${c}`).join(", ") },
            { key: "amenities", label: "Amenities", render: (v) => <div className="d-tags">{v.amenities.map((a) => <span key={a} className="d-tag">{a}</span>)}</div> },
            { key: "upcoming_trips", label: "Upcoming trips", align: "right" },
          ]} />
      )}
      <NewVehicle onCreated={(m) => { setMsg(m); reload(); }} />
    </Page>
  );
}
