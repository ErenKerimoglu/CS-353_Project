import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../../api/client";
import { formatDateTime } from "../../api/format";
import Button from "../../components/Button";
import ErrorBanner from "../../components/ErrorBanner";
import FormField from "../../components/FormField";
import Page from "../../components/Page";
import Spinner from "../../components/Spinner";
import useApi from "./useApi";
import "./b.css";

const MAX_COMMENT = 1000;

export default function NewReviewPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const tripId = params.get("trip_id");
  const trip = useApi(tripId && `/trips/${encodeURIComponent(tripId)}`);
  const [rating, setRating] = useState(0);
  const [comment, setComment] = useState("");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await api.post("/reviews", { trip_id: trip.data.trip_id, rating, comment });
      navigate("/reviews", { state: { created: true } });
    } catch (err) {                         // e.g. NOT_ELIGIBLE or ALREADY_REVIEWED
      setError(err);
      setBusy(false);
    }
  };

  return (
    <Page title="Rate your trip">
      {!tripId && <div className="empty">Choose a past trip in <Link to="/bookings">your reservations</Link> to review it.</div>}
      {trip.loading && <Spinner />}
      <ErrorBanner error={trip.error} />
      {trip.data && (
        <form className="card form" onSubmit={submit}>
          <div>
            <h2>{trip.data.trip_code} · {trip.data.origin} → {trip.data.destination}</h2>
            <p className="muted">{trip.data.company_name} · {formatDateTime(trip.data.departure_time)}</p>
          </div>
          <ErrorBanner error={error} />
          <fieldset className="b-star-input">
            <legend>Rating</legend>
            {[1, 2, 3, 4, 5].map((n) => (
              <label key={n} className={n <= rating ? "is-on" : ""} title={`${n} of 5`}>
                <input type="radio" name="rating" value={n} checked={rating === n} onChange={() => setRating(n)}
                  aria-label={`${n} of 5 stars`} required />
                <span aria-hidden="true">★</span>
              </label>
            ))}
          </fieldset>
          <FormField label="Comment (optional)" hint={`${comment.length} / ${MAX_COMMENT}`}>
            <textarea rows="5" maxLength={MAX_COMMENT} value={comment} onChange={(e) => setComment(e.target.value)} />
          </FormField>
          <div className="b-submit"><Button type="submit" loading={busy} disabled={rating === 0}>Send review</Button></div>
        </form>
      )}
    </Page>
  );
}
