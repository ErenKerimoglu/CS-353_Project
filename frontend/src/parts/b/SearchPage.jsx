import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { formatDateTime, formatMinutes, formatTRY, formatTime, toISODate } from "../../api/format";
import { useAuth } from "../../auth/AuthContext";
import Button from "../../components/Button";
import DataTable from "../../components/DataTable";
import ErrorBanner from "../../components/ErrorBanner";
import FormField from "../../components/FormField";
import Page from "../../components/Page";
import Spinner from "../../components/Spinner";
import CitySelect from "./CitySelect";
import { PASSENGER_OPTIONS, TRANSPORT_LABELS, bookLinkFor, dayDifference, mayBook } from "./helpers";
import useApi from "./useApi";
import "./b.css";

const TABS = [["one_way", "One way"], ["round_trip", "Round trip"], ["two_leg", "Two-leg journey"]];
const CONNECTIONS = [["45-180", "45 min – 3 h"], ["45-360", "45 min – 6 h"], ["90-360", "1 h 30 min – 6 h"], ["45-720", "45 min – 12 h"]];

// The search lives in the address bar: results can be linked and the Back button works.
const DEFAULTS = {
  type: "one_way", origin_city: "", destination_city: "", date: "", return_date: "", passengers: "1",
  transport_type: "", max_price: "", max_hours: "", company_id: "", sort: "price", connection: "45-360",
};
const fromUrl = (params) => Object.fromEntries(Object.entries(DEFAULTS).map(([k, v]) => [k, params.get(k) ?? v]));
const toUrl = (form) => Object.fromEntries(Object.entries(form).filter(([k, v]) => v !== "" && v !== DEFAULTS[k]));

/** Request for the API, or null while a required field is empty. */
function buildRequest(s) {
  const cities = { origin_city: s.origin_city, destination_city: s.destination_city, passengers: s.passengers };
  if (!s.origin_city || !s.destination_city || !s.date) return null;
  if (s.type === "round_trip") {
    return s.return_date ? { path: "/search/round-trip", params: { ...cities, out_date: s.date, return_date: s.return_date } } : null;
  }
  if (s.type === "two_leg") {
    const [min, max] = s.connection.split("-");
    return { path: "/search/two-leg", params: { ...cities, date: s.date, min_connection_min: min, max_connection_min: max } };
  }
  return {
    path: "/search",
    params: { ...cities, date: s.date, transport_type: s.transport_type, max_price: s.max_price,
      max_hours: s.max_hours, company_id: s.company_id, sort: s.sort },
  };
}

function Arrival({ departure, arrival }) {
  const days = dayDifference(departure, arrival);
  return <>{formatTime(arrival)}{days > 0 && <sup title={`arrives ${days} day(s) later`}> +{days}</sup>}</>;
}

function BookLink({ booking }) {
  const { user } = useAuth();
  if (!mayBook(user)) return null;
  if (booking.classes.includes(null)) return <span className="muted small">No class has {booking.passengers} free seats</span>;
  return <Link className="btn btn-primary b-btn-small" to={bookLinkFor(user, booking)}>Book</Link>;
}

const TripLink = ({ id, code, company, passengers }) => (
  <><Link to={`/trips/${id}?passengers=${passengers}`}>{code}</Link><br /><span className="muted small">{company}</span></>
);

function OneWayResults({ items, passengers }) {
  return (
    <DataTable rows={items} rowKey="trip_id" columns={[
      { key: "trip_code", label: "Trip", render: (r) => <TripLink id={r.trip_id} code={r.trip_code} company={r.company_name} passengers={passengers} /> },
      { key: "transport_type", label: "Type", render: (r) => TRANSPORT_LABELS[r.transport_type] },
      { key: "route", label: "From → To", render: (r) => `${r.origin_station} → ${r.destination_station}` },
      { key: "departure_time", label: "Departs → arrives", render: (r) => (
        <span className="b-nowrap">{formatTime(r.departure_time)} → <Arrival departure={r.departure_time} arrival={r.arrival_time} /></span>) },
      { key: "duration_min", label: "Duration", render: (r) => <span className="b-nowrap">{formatMinutes(r.duration_min)}</span> },
      { key: "min_price", label: "Price from", align: "right", render: (r) => <span className="b-nowrap">{formatTRY(r.min_price)}</span> },
      { key: "available_seats", label: "Seats left", align: "right" },
      { key: "actions", label: "", align: "right", render: (r) => (
        <div className="b-actions">
          <Link className="btn btn-secondary b-btn-small" to={`/trips/${r.trip_id}?passengers=${passengers}`}>Details</Link>
          <BookLink booking={{ type: "one_way", trips: [r.trip_id], classes: [r.book_class], passengers }} />
        </div>) },
    ]} />
  );
}

function RoundTripResults({ items, passengers }) {
  const leg = (r, n) => (
    <TripLink id={r[`${n}_trip`]} code={r[`${n}_code`]} company={r[`${n}_company`]} passengers={passengers} />);
  const times = (r, n) => (
    <span className="b-nowrap">{formatDateTime(r[`${n}_departure`])} → <Arrival departure={r[`${n}_departure`]} arrival={r[`${n}_arrival`]} /></span>);
  return (
    <>
      <DataTable rows={items.map((r) => ({ ...r, id: `${r.outbound_trip}-${r.return_trip}` }))} rowKey="id" columns={[
        { key: "outbound", label: "Outbound", render: (r) => leg(r, "outbound") },
        { key: "outbound_departure", label: "Departs → arrives", render: (r) => times(r, "outbound") },
        { key: "return", label: "Return", render: (r) => leg(r, "return") },
        { key: "return_departure", label: "Departs → arrives", render: (r) => times(r, "return") },
        { key: "total_price", label: "Total / person from", align: "right", render: (r) => <span className="b-nowrap">{formatTRY(r.total_price)}</span> },
        { key: "actions", label: "", align: "right", render: (r) => (
          <BookLink booking={{ type: "round_trip", trips: [r.outbound_trip, r.return_trip], classes: [r.outbound_class, r.return_class], passengers }} />) },
      ]} />
      <p className="muted small">Both trips are booked in one reservation.</p>
    </>
  );
}

function TwoLegResults({ items, passengers }) {
  const leg = (r, n) => (
    <li>
      <Link to={`/trips/${r[`${n}_trip`]}?passengers=${passengers}`}>{r[`${n}_code`]}</Link> {r[`${n}_company`]} ·{" "}
      {r[`${n}_departs_from`]} {formatTime(r[`${n}_departure`])} → {r[`${n}_arrives_at`]}{" "}
      <Arrival departure={r[`${n}_departure`]} arrival={r[`${n}_arrival`]} />
    </li>);
  return (
    <>
      {items.map((r) => {
        const change = r.first_arrives_at !== r.second_departs_from;
        return (
          <article key={`${r.first_trip}-${r.second_trip}`} className="card b-journey">
            <div>
              <div className="b-facts">
                <strong>{formatTRY(r.total_price)}</strong>
                <span>per person from · total {formatMinutes(r.total_duration_min)}</span>
                <span className="b-chip">1 connection · {r.connection_city}</span>
                {change && <span className="b-chip b-chip-warning">Station change</span>}
              </div>
              <ol className="b-legs">
                {leg(r, "first")}
                <li className="b-connection">
                  {formatMinutes(r.connection_time_min)} {change
                    ? `to get from ${r.first_arrives_at} to ${r.second_departs_from}`
                    : `at ${r.first_arrives_at} (same station)`}
                </li>
                {leg(r, "second")}
              </ol>
            </div>
            <BookLink booking={{ type: "two_leg", trips: [r.first_trip, r.second_trip], classes: [r.first_class, r.second_class], passengers }} />
          </article>
        );
      })}
      <p className="muted small">When the station changes, at least 2 hours are kept free between the two trips.</p>
    </>
  );
}

const RESULTS = { one_way: OneWayResults, round_trip: RoundTripResults, two_leg: TwoLegResults };

function NoResults({ search, onTwoLeg }) {
  const { user } = useAuth();
  const alert = new URLSearchParams({
    origin_city: search.origin_city, destination_city: search.destination_city, start_date: search.date, end_date: search.date,
    ...(search.type === "one_way" && search.transport_type && { transport_type: search.transport_type }),
    ...(search.type === "one_way" && search.max_price && { max_price: search.max_price }),
  });
  return (
    <div className="empty">
      <p><strong>No trips found</strong></p>
      <p>
        Try another date or fewer filters
        {search.type !== "two_leg" && <>, look for a <Button variant="link" onClick={onTwoLeg}>two-leg journey</Button></>}
        {mayBook(user) && <>, or <Link to={`/alerts?${alert}`}>create a price alert</Link></>}.
      </p>
    </div>
  );
}

export default function SearchPage() {
  const [params, setParams] = useSearchParams();
  const search = fromUrl(params);
  const urlKey = params.toString();
  const [form, setForm] = useState(search);
  const [cityError, setCityError] = useState(null);

  useEffect(() => {                         // Back / Forward and links change the form, too
    setForm(fromUrl(new URLSearchParams(urlKey)));
    setCityError(null);
  }, [urlKey]);

  const cities = useApi("/cities");
  const companies = useApi("/companies");
  const request = search.origin_city !== search.destination_city ? buildRequest(search) : null;
  const results = useApi(request?.path ?? null, request?.params);

  const set = (name) => (e) => setForm({ ...form, [name]: e.target.value });
  const setCity = (name) => (city) => setForm({ ...form, [name]: city });
  const openTab = (type) => setParams(toUrl({ ...form, type }));
  const submit = (e) => {
    e.preventDefault();
    if (form.origin_city === form.destination_city) {
      setCityError("Choose a different city");
      return;
    }
    setCityError(null);
    setParams(toUrl(form));
    results.reload();                       // also repeats an unchanged search
  };

  const type = RESULTS[form.type] ? form.type : "one_way";
  const cityList = cities.data?.items ?? [];
  const Results = RESULTS[search.type] ?? OneWayResults;
  const today = toISODate(new Date());

  return (
    <Page title="Find a trip">
      <div className="b-tabs" role="group" aria-label="Kind of journey">
        {TABS.map(([id, label]) => (
          <button key={id} type="button" aria-pressed={type === id} className={`b-tab${type === id ? " is-active" : ""}`}
            onClick={() => openTab(id)}>{label}</button>
        ))}
      </div>
      <form className="card form" onSubmit={submit}>
        <ErrorBanner error={cities.error} />
        <div className="form-row">
          <FormField label="From">
            <CitySelect cities={cityList} value={form.origin_city} onChange={setCity("origin_city")} />
          </FormField>
          <FormField label="To" error={cityError}>
            <CitySelect cities={cityList} value={form.destination_city} onChange={setCity("destination_city")} />
          </FormField>
          <FormField label={type === "round_trip" ? "Departure" : "Date"}>
            <input type="date" value={form.date} min={today} onChange={set("date")} required />
          </FormField>
          {type === "round_trip" && (
            <FormField label="Return">
              <input type="date" value={form.return_date} min={form.date || today} onChange={set("return_date")} required />
            </FormField>
          )}
          <FormField label="Passengers">
            <select value={form.passengers} onChange={set("passengers")}>
              {PASSENGER_OPTIONS.map((n) => <option key={n}>{n}</option>)}
            </select>
          </FormField>
          {type === "two_leg" && (
            <FormField label="Connection time">
              <select value={form.connection} onChange={set("connection")}>
                {CONNECTIONS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            </FormField>
          )}
        </div>
        {type === "one_way" && (
          <div className="form-row">
            <FormField label="Transportation type">
              <select value={form.transport_type} onChange={set("transport_type")}>
                <option value="">Any</option>
                {Object.entries(TRANSPORT_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            </FormField>
            <FormField label="Max. price (TRY)">
              <input type="number" min="1" step="any" value={form.max_price} onChange={set("max_price")} />
            </FormField>
            <FormField label="Max. duration (h)">
              <input type="number" min="1" max="1000" step="1" value={form.max_hours} onChange={set("max_hours")} />
            </FormField>
            <FormField label="Company">
              <select value={form.company_id} onChange={set("company_id")}>
                <option value="">Any</option>
                {(companies.data?.items ?? []).map((c) => <option key={c.user_id} value={c.user_id}>{c.company_name}</option>)}
              </select>
            </FormField>
            <FormField label="Sort by">
              <select value={form.sort} onChange={set("sort")}>
                <option value="price">Price</option>
                <option value="duration">Duration</option>
                <option value="departure">Departure time</option>
              </select>
            </FormField>
          </div>
        )}
        <div className="b-submit"><Button type="submit" loading={results.loading}>Search</Button></div>
      </form>

      <ErrorBanner error={results.error} />
      {results.loading && <Spinner label="Searching trips…" />}
      {results.data && (results.data.items.length > 0
        ? <Results items={results.data.items} passengers={search.passengers} />
        : <NoResults search={search} onTwoLeg={() => openTab("two_leg")} />)}
    </Page>
  );
}
