import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { formatDate, formatDateTime, formatMinutes, formatTRY, formatTime } from "../../api/format";
import { useAuth } from "../../auth/AuthContext";
import DataTable from "../../components/DataTable";
import ErrorBanner from "../../components/ErrorBanner";
import Notice from "../../components/Notice";
import Page from "../../components/Page";
import Spinner from "../../components/Spinner";
import SeatMap from "./SeatMap";
import Stars from "./Stars";
import { PASSENGER_OPTIONS, TRANSPORT_LABELS, bookLinkFor, dayDifference, mayBook } from "./helpers";
import useApi from "./useApi";
import "./b.css";

const websiteUrl = (site) => (/^https?:\/\//i.test(site) ? site : `https://${site}`);

/** Loading / error / content of one section, so a failing section does not hide the rest of the page. */
function Section({ title, request, children }) {
  return (
    <section className="card">
      <h2>{title}</h2>
      {request.loading && <Spinner />}
      <ErrorBanner error={request.error} />
      {request.data && children(request.data.items)}
    </section>
  );
}

export default function TripPage() {
  const { tripId } = useParams();
  const [params] = useSearchParams();
  const { user } = useAuth();
  const requested = Number(params.get("passengers"));
  const [passengers, setPassengers] = useState(PASSENGER_OPTIONS.includes(requested) ? requested : 1);

  const base = `/trips/${encodeURIComponent(tripId)}`;
  const trip = useApi(base);
  const found = trip.data ? base : null;                  // no further requests for an unknown trip
  const fares = useApi(found && `${found}/fares`);
  const seats = useApi(found && `${found}/seats`);
  const reviews = useApi(found && `${found}/reviews`);

  if (trip.loading) return <Spinner label="Loading trip…" />;
  if (trip.error) {
    return (
      <Page title={trip.error.status === 404 ? "Trip not found" : "Trip"}>
        <ErrorBanner error={trip.error} />
        <Link to="/search">Back to search</Link>
      </Page>
    );
  }

  const t = trip.data;
  const isOpen = ["scheduled", "delayed"].includes(t.trip_status) && new Date(t.departure_time) > new Date();
  const canBook = isOpen && mayBook(user);
  const lastRule = t.policy_rules[t.policy_rules.length - 1];

  const fareColumns = [
    { key: "fare_class", label: "Fare class", render: (f) => <span className="b-cap">{f.fare_class}</span> },
    { key: "price", label: "Price", align: "right", render: (f) => formatTRY(f.price) },
    { key: "baggage_allowance", label: "Baggage", align: "right", render: (f) => `${f.baggage_allowance} kg` },
  ];
  if (isOpen) {                                           // free seats mean nothing after the departure
    fareColumns.push({
      key: "available_seats", label: "Free seats", align: "right",
      render: (f) => `${f.available_seats} / ${f.total_seats}`,
    });
  }
  if (canBook) {
    fareColumns.push({
      key: "book", label: "", align: "right",
      render: (f) => {
        const enough = f.available_seats >= passengers;
        const to = bookLinkFor(user, { type: "one_way", trips: [t.trip_id], classes: [f.fare_class], passengers });
        return (
          <Link className={`btn b-btn-small ${enough ? "btn-primary" : "btn-secondary"}`} to={to}>
            {enough ? "Book this class" : "Join waiting list"}
          </Link>
        );
      },
    });
  }

  return (
    <Page title={`${t.trip_code} · ${t.origin} → ${t.destination}`}>
      {t.trip_status === "cancelled" && <Notice type="warning">This trip was cancelled by the company.</Notice>}
      {t.trip_status === "delayed" && <Notice type="warning">This trip is delayed. Check the times below.</Notice>}
      {!isOpen && t.trip_status !== "cancelled" && <Notice>This trip has already departed and can no longer be booked.</Notice>}

      <div className="b-columns">
        <div>
          <section className="card">
            <h2>{t.company_name}</h2>
            <p className="b-facts">
              {t.company_rating === null
                ? <span className="muted">No ratings yet</span>
                : <span><Stars rating={t.company_rating} /> {t.company_rating.toFixed(1)} / 5</span>}
              {t.website && <a href={websiteUrl(t.website)} target="_blank" rel="noreferrer">{t.website}</a>}
            </p>
            <p className="b-facts">
              <span>{TRANSPORT_LABELS[t.transport_type]}</span>
              <span>{t.vehicle_model}</span>
              {t.amenities.map((a) => <span key={a} className="b-chip">{a}</span>)}
            </p>

            <h3>Schedule</h3>
            <p className="muted small">{formatDateTime(t.departure_time)} · {formatMinutes(t.duration_min)}</p>
            <ol className="b-timeline">
              {t.schedule.map((s) => {
                const days = dayDifference(t.departure_time, s.time);
                return (
                  <li key={s.stop_order}>
                    <time dateTime={s.time}>{formatTime(s.time)}{days > 0 && <sup> +{days}</sup>}</time>
                    <span>{s.station_name}</span>
                  </li>
                );
              })}
            </ol>
          </section>

          <Section title="Fares" request={fares}>
            {(items) => (
              <>
                {canBook && (
                  <label className="b-inline-field">
                    Passengers
                    <select value={passengers} onChange={(e) => setPassengers(Number(e.target.value))}>
                      {PASSENGER_OPTIONS.map((n) => <option key={n}>{n}</option>)}
                    </select>
                  </label>
                )}
                <DataTable columns={fareColumns} rows={items} rowKey="fare_class" empty="No fares have been published." />
              </>
            )}
          </Section>

          <section className="card">
            <h2>Cancellation policy</h2>
            <p className="muted small">{t.policy_name}</p>
            <DataTable rows={t.policy_rules} rowKey="min_hours_before" empty="No refund after booking."
              columns={[
                { key: "min_hours_before", label: "Cancelled", render: (r) => `≥ ${r.min_hours_before} h before departure` },
                { key: "refund_percentage", label: "Refund", align: "right", render: (r) => `${r.refund_percentage} %` },
                { key: "cancellation_fee", label: "Fee", align: "right", render: (r) => formatTRY(r.cancellation_fee) },
              ]} />
            {lastRule?.min_hours_before > 0 && (
              <p className="muted small">No refund later than {lastRule.min_hours_before} h before departure.</p>
            )}
          </section>
        </div>

        <div>
          {isOpen && <Section title="Seat map" request={seats}>{(items) => <SeatMap seats={items} />}</Section>}

          <Section title={`Reviews of ${t.company_name}`} request={reviews}>
            {(items) => (items.length === 0 ? <div className="empty">No reviews yet.</div> : (
              <ul className="b-reviews">
                {items.map((r, i) => (
                  <li key={i}>
                    <div className="b-facts">
                      <Stars rating={r.rating} />
                      <strong>{r.customer_first_name}</strong>
                      <span className="muted small">{r.trip_code} · {formatDate(r.review_date)}</span>
                    </div>
                    {r.comment && <p>{r.comment}</p>}
                  </li>
                ))}
              </ul>
            ))}
          </Section>
        </div>
      </div>
    </Page>
  );
}
