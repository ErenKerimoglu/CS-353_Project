// Part C – /book: the 4-step booking page (PART_C §C3). Reads the /book URL of the contract (bookUrl.js),
// loads the trips through Part B's endpoints (fixtures until B is merged), keeps the form state and maps the
// server's errors back to the right step:
//   SEAT_TAKEN -> seats step, seat now shown taken · FARE_FULL -> trip step with the waiting-list panel
//   INVALID_DISCOUNT -> discount field · INSUFFICIENT_POINTS -> points box · others -> banner
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import Button from "../../components/Button";
import ErrorBanner from "../../components/ErrorBanner";
import Page from "../../components/Page";
import Spinner from "../../components/Spinner";
import { formatTRY } from "../../api/format";
import { cApi } from "./api";
import BookPassengersStep from "./BookPassengersStep";
import BookPaymentStep from "./BookPaymentStep";
import BookSeatsStep from "./BookSeatsStep";
import BookSummary from "./BookSummary";
import BookTripStep, { fullSegments } from "./BookTripStep";
import {
  amountToPay, buildBody, buildQuoteBody, cardErrors, hasErrors, newPassenger, passengerErrors, releaseSeat,
  splitName, toggleSeat,
} from "./bookingState";
import { parseBookParams } from "./bookUrl";
import { TRIP_TYPE_LABEL } from "./labels";
import { FixtureNote } from "./ui";
import "./c.css";

const STEPS = ["Trip", "Passengers", "Seats", "Payment"];
const EMPTY_CARD = { method: "credit_card", card_holder: "", card_number: "", expiry: "", cvc: "" };

/** trips + chosen fare + seat map of every segment */
async function loadSegments(booking) {
  return Promise.all(booking.tripIds.map(async (tripId, i) => {
    const [trip, fares, seats] = await Promise.all([cApi.trip(tripId), cApi.fares(tripId), cApi.seats(tripId)]);
    return {
      segment_no: i + 1, trip_id: tripId, fare_class: booking.classes[i], trip, seats: seats.items,
      fare: fares.items.find((f) => f.fare_class === booking.classes[i]) ?? null,
      fixture: !!(trip._fixture || fares._fixture || seats._fixture),
    };
  }));
}

/** fixture mode only: the trigger message "Fare class economy of trip 1 is fully booked" names the full fare */
export function markFromError(segments, err) {
  const m = err?.code === "FARE_FULL" && String(err.message).match(/Fare class (\w+) of trip (\d+)/);
  if (!m) return segments;
  return segments.map((s) => (s.fixture && s.fare && s.trip_id === Number(m[2]) && s.fare_class === m[1]
    ? { ...s, fare: { ...s.fare, available_seats: 0 } } : s));
}

export default function BookPage() {
  const [params] = useSearchParams();
  const key = params.toString();
  const booking = useMemo(() => parseBookParams(new URLSearchParams(key)), [key]);
  if (booking.error) {
    return (
      <Page title="Book a trip">
        <ErrorBanner error={booking.error} />
        <Link to="/search">Search trips</Link>
      </Page>
    );
  }
  return <BookFlow key={key} booking={booking} />;
}

function BookFlow({ booking }) {
  const navigate = useNavigate();
  const { user } = useAuth();
  const segmentNos = booking.tripIds.map((_, i) => i + 1);

  const [segments, setSegments] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [step, setStep] = useState(0);
  const [passengers, setPassengers] = useState(() => Array.from({ length: booking.passengers }, (_, i) =>
    newPassenger(segmentNos, i === 0 ? splitName(user?.display_name) : {})));
  const [passErrs, setPassErrs] = useState(null);
  const [quote, setQuote] = useState(null);
  const [codeInput, setCodeInput] = useState("");
  const [appliedCode, setAppliedCode] = useState(null);
  const [codeError, setCodeError] = useState(null);
  const [applying, setApplying] = useState(false);
  const [redeem, setRedeem] = useState(null);
  const [redeemError, setRedeemError] = useState(null);
  const [card, setCard] = useState(EMPTY_CARD);
  const [cardErrs, setCardErrs] = useState({});
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  // trips, fares, seats
  useEffect(() => {
    loadSegments(booking).then(setSegments).catch(setLoadError);
  }, [booking]);

  // price summary (no discount yet)
  useEffect(() => {
    cApi.quote(buildQuoteBody(booking, booking.passengers, null)).then(setQuote).catch(setError);
  }, [booking]);

  // passenger 1 = the customer: birth date from the account page if Part A's endpoint is available
  useEffect(() => {
    api.get("/account").then((acc) => {
      const birth = acc?.date_of_birth ?? acc?.birth_date;
      if (!birth) return;
      setPassengers((ps) => (ps[0].birth_date ? ps : [{ ...ps[0], birth_date: String(birth).slice(0, 10) }, ...ps.slice(1)]));
    }).catch(() => {});
  }, []);

  const payCard = amountToPay(quote?.total_price, redeem) > 0;
  const blocked = segments ? fullSegments(segments, booking.passengers).length > 0 || segments.some((s) => !s.fare) : true;

  const setPassenger = (i, field, value) => {
    setPassengers((ps) => ps.map((p, j) => (j === i ? { ...p, [field]: value } : p)));
    if (passErrs) setPassErrs(null);
  };

  const applyCode = async () => {
    const code = codeInput.trim().toUpperCase();
    setApplying(true); setCodeError(null);
    try {
      setQuote(await cApi.quote(buildQuoteBody(booking, booking.passengers, code)));
      setAppliedCode(code);
    } catch (err) {
      setCodeError(err.code === "INVALID_DISCOUNT" ? err.message : err.message || "Could not apply the code.");
    } finally {
      setApplying(false);
    }
  };

  const removeCode = async () => {
    setAppliedCode(null); setCodeInput(""); setCodeError(null);
    setQuote(await cApi.quote(buildQuoteBody(booking, booking.passengers, null)).catch(() => quote));
  };

  const next = () => {
    setError(null);
    if (step === 1) {
      const errs = passengerErrors(passengers);
      if (hasErrors(errs)) { setPassErrs(errs); return; }
    }
    setStep((s) => s + 1);
  };

  /** reload trip data after SEAT_TAKEN / FARE_FULL. With real data (Part B) taken seats and full fares are
   *  visible; fixture data does not know them, so then the error itself is used (see markFromError). */
  const refreshSegments = async (err) => {
    const fresh = markFromError(await loadSegments(booking), err);
    setSegments(fresh);
    setPassengers((ps) => {
      if (fresh.some((s) => s.fixture) && err?.code === "SEAT_TAKEN") {
        return ps.map((p) => ({ ...p, seats: Object.fromEntries(Object.keys(p.seats).map((k) => [k, null])) }));
      }
      return fresh.reduce((acc, s) => s.seats.filter((x) => x.is_taken)
        .reduce((a, x) => releaseSeat(a, s.segment_no, x.seat_no), acc), ps);
    });
    return fresh;
  };

  const submit = async () => {
    setError(null); setRedeemError(null);
    if (payCard) {
      const errs = cardErrors(card);
      setCardErrs(errs);
      if (hasErrors(errs)) return;
    }
    setBusy(true);
    try {
      const res = await cApi.createBooking(buildBody(booking, { passengers, appliedCode, payCard, card, redeem }));
      navigate(`/bookings/${res.booking_id}?new=1`);
    } catch (err) {
      await handleBookingError(err);
    } finally {
      setBusy(false);
    }
  };

  const handleBookingError = async (err) => {
    switch (err.code) {
      case "SEAT_TAKEN":
        await refreshSegments(err).catch(() => {});
        setStep(2);
        setError("One of the chosen seats has just been taken by someone else. It is now shown as taken – "
          + "please choose another seat or leave it on automatic.");
        break;
      case "FARE_FULL":
        await refreshSegments(err).catch(() => {});
        setStep(0);
        setError(`${err.message}. You can join the waiting list below.`);
        break;
      case "INVALID_DISCOUNT":
        setAppliedCode(null);
        setCodeError(err.message);
        setQuote(await cApi.quote(buildQuoteBody(booking, booking.passengers, null)).catch(() => quote));
        break;
      case "INSUFFICIENT_POINTS":
        setRedeemError(err.message);
        break;
      default:
        setError(err);
    }
  };

  if (loadError) {
    return (
      <Page title="Book a trip">
        <ErrorBanner error={loadError.status === 404 ? "This trip does not exist." : loadError} />
        <Link to="/search">Search trips</Link>
      </Page>
    );
  }
  if (!segments) return <Page title="Book a trip"><Spinner label="Loading trip details…" /></Page>;

  const codes = segments.map((s) => s.trip.trip_code).join(" / ");
  return (
    <Page title={`Book: ${TRIP_TYPE_LABEL[booking.type].toLowerCase()} ${codes}`}>
      <ol className="c-steps">
        {STEPS.map((label, i) => (
          <li key={label} className={i === step ? "active" : i < step ? "done" : ""}>{i + 1}. {label}</li>
        ))}
      </ol>
      <FixtureNote show={segments.some((s) => s.fixture)} />
      <ErrorBanner error={error} onClose={() => setError(null)} />

      <div className="c-book">
        <div>
          {step === 0 && <BookTripStep booking={booking} segments={segments} passengers={booking.passengers} />}
          {step === 1 && <BookPassengersStep passengers={passengers} errors={passErrs} onChange={setPassenger} />}
          {step === 2 && (
            <BookSeatsStep booking={booking} segments={segments} passengers={passengers}
              onToggle={(seg, i, seat) => setPassengers((ps) => toggleSeat(ps, seg, i, seat))}
              onAutoAll={(seg) => setPassengers((ps) => ps.map((p) => ({ ...p, seats: { ...p.seats, [seg]: null } })))} />
          )}
          {step === 3 && (
            <BookPaymentStep tripIds={booking.tripIds} total={quote?.total_price}
              codeInput={codeInput} appliedCode={appliedCode} codeError={codeError} applying={applying}
              onCodeInput={(v) => { setCodeInput(v); setCodeError(null); }} onApply={applyCode} onRemoveCode={removeCode}
              onRedeem={(r) => { setRedeem(r); setRedeemError(null); }} redeemError={redeemError}
              payCard={payCard} card={card} cardErrs={cardErrs}
              onCard={(f, v) => { setCard((c) => ({ ...c, [f]: v })); setCardErrs((e) => ({ ...e, [f]: undefined })); }} />
          )}

          <div className="c-actions">
            {step > 0 ? <Button variant="secondary" onClick={() => { setError(null); setStep((s) => s - 1); }}>Back</Button> : <span />}
            {step < 3
              ? <Button onClick={next} disabled={step === 0 && blocked}>Continue</Button>
              : <Button onClick={submit} loading={busy} disabled={!quote}>
                  Confirm and pay {quote ? formatTRY(amountToPay(quote.total_price, redeem)) : ""}
                </Button>}
          </div>
        </div>
        <BookSummary quote={quote} appliedCode={appliedCode} redeem={redeem}
          passengers={booking.passengers} segments={segments.length} />
      </div>
    </Page>
  );
}
