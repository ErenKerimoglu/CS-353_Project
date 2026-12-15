// Part C – /book step 2 "Passengers": one card per passenger (name, birth date, type).
import FormField from "../../components/FormField";
import { NAME_MAX } from "./bookingState";
import { PASSENGER_TYPES } from "./labels";

export default function BookPassengersStep({ passengers, errors, onChange }) {
  const today = new Date().toISOString().slice(0, 10);
  return passengers.map((p, i) => {
    const e = errors?.[i] ?? {};
    return (
      <div className="card" key={i}>
        <h2>Passenger {i + 1}</h2>
        <div className="form-row">
          <FormField label="First name" error={e.first_name}>
            <input value={p.first_name} maxLength={NAME_MAX} onChange={(ev) => onChange(i, "first_name", ev.target.value)} />
          </FormField>
          <FormField label="Last name" error={e.last_name}>
            <input value={p.last_name} maxLength={NAME_MAX} onChange={(ev) => onChange(i, "last_name", ev.target.value)} />
          </FormField>
          <FormField label="Birth date" error={e.birth_date}>
            <input type="date" value={p.birth_date} max={today} onChange={(ev) => onChange(i, "birth_date", ev.target.value)} />
          </FormField>
          <FormField label="Type">
            <select value={p.passenger_type} onChange={(ev) => onChange(i, "passenger_type", ev.target.value)}>
              {PASSENGER_TYPES.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
            </select>
          </FormField>
        </div>
      </div>
    );
  });
}
