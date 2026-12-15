// Part C – /waitlist: open offers on top (countdown + "Book now"), then the customer's queue entries
// ("You are #2 in the queue", Leave), then the history. Refreshes every 30 s so a new offer shows up.
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import Button from "../../components/Button";
import ConfirmDialog from "../../components/ConfirmDialog";
import DataTable from "../../components/DataTable";
import ErrorBanner from "../../components/ErrorBanner";
import Notice from "../../components/Notice";
import Page from "../../components/Page";
import Spinner from "../../components/Spinner";
import { formatDateTime } from "../../api/format";
import { cApi } from "./api";
import { buildBookUrl } from "./bookUrl";
import Countdown, { endFromSeconds } from "./Countdown";
import { FARE_CLASS_LABEL, WAITLIST_STATUS } from "./labels";
import { StatusBadge } from "./ui";
import { useLoad } from "./useLoad";

const REFRESH_MS = 30_000;
const route = (e) => `${e.origin_city} → ${e.destination_city}`;
const fare = (e) => FARE_CLASS_LABEL[e.fare_class] ?? e.fare_class;

export const offerBookUrl = (e) => buildBookUrl({
  type: "one_way", tripIds: [e.trip_id], classes: [e.fare_class], passengers: e.requested_seats, waitlistEntry: e.entry_id,
});

export default function WaitlistPage() {
  const navigate = useNavigate();
  const { data, error, loading, reload } = useLoad(() => cApi.waitlist(), []);
  const [leaving, setLeaving] = useState(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState(null);
  const [notice, setNotice] = useState(null);

  useEffect(() => {
    const t = setInterval(reload, REFRESH_MS);
    return () => clearInterval(t);
  }, [reload]);

  const leave = async () => {
    setBusy(true); setActionError(null);
    try {
      await cApi.leaveWaitlist(leaving.entry_id);
      setNotice(`You left the waiting list of ${leaving.trip_code}.`);
      setLeaving(null);
      reload();
    } catch (err) {
      setActionError(err);
    } finally {
      setBusy(false);
    }
  };

  if (loading && !data) return <Page title="Waiting list"><Spinner /></Page>;

  const items = data?.items ?? [];
  const offers = items.filter((e) => e.entry_status === "offered" && e.offer_seconds_left > 0);
  const waiting = items.filter((e) => e.entry_status === "waiting");
  const history = items.filter((e) => !offers.includes(e) && !waiting.includes(e));

  const waitingColumns = [
    { key: "trip_code", label: "Trip" },
    { key: "route", label: "Route", render: route },
    { key: "departure_time", label: "Departs", render: (e) => formatDateTime(e.departure_time) },
    { key: "fare_class", label: "Class", render: fare },
    { key: "requested_seats", label: "Seats", align: "right" },
    { key: "queue_position", label: "Queue", render: (e) => `You are #${e.queue_position} in the queue` },
    { key: "actions", label: "", align: "right",
      render: (e) => <Button variant="secondary" onClick={() => setLeaving(e)}>Leave</Button> },
  ];
  const historyColumns = [
    { key: "trip_code", label: "Trip" },
    { key: "route", label: "Route", render: route },
    { key: "departure_time", label: "Departs", render: (e) => formatDateTime(e.departure_time) },
    { key: "fare_class", label: "Class", render: fare },
    { key: "joined_at", label: "Joined", render: (e) => formatDateTime(e.joined_at) },
    { key: "entry_status", label: "Status", render: (e) => <StatusBadge map={WAITLIST_STATUS} value={e.entry_status} /> },
  ];

  return (
    <Page title="Waiting list">
      <ErrorBanner error={error || actionError} />
      <Notice type="success">{notice}</Notice>

      <h2>Offers</h2>
      {offers.length === 0 ? (
        <div className="empty" style={{ marginBottom: "1.5rem" }}>
          No open offers. When a seat you are waiting for is released, it is offered to you here for 2 hours.
        </div>
      ) : offers.map((e) => (
        <div className="card" key={e.entry_id}>
          <div className="c-section-head">
            <h2>A seat is available</h2>
            <Countdown seconds={e.offer_seconds_left} onExpire={reload} />
          </div>
          <p>
            {e.trip_code} · {route(e)} · {fare(e)} · {formatDateTime(e.departure_time)} · {e.requested_seats} seat(s).
            {" "}Offer valid until {formatDateTime(endFromSeconds(e.offer_seconds_left))}.
          </p>
          <Button onClick={() => navigate(offerBookUrl(e))}>Book now</Button>
        </div>
      ))}

      <h2>In the queue</h2>
      <div style={{ marginBottom: "1.5rem" }}>
        <DataTable columns={waitingColumns} rows={waiting} rowKey="entry_id"
          empty="You are not waiting for any trip. When a fare is fully booked, the booking page lets you join its waiting list." />
      </div>

      {history.length > 0 && (
        <>
          <h2>History</h2>
          <DataTable columns={historyColumns} rows={history} rowKey="entry_id" />
        </>
      )}

      <ConfirmDialog open={!!leaving} title="Leave the waiting list?" danger busy={busy} confirmLabel="Leave"
        message={leaving ? `You will lose your place in the queue for ${leaving.trip_code}.` : null}
        onConfirm={leave} onCancel={() => setLeaving(null)} />
    </Page>
  );
}
