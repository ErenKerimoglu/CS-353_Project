import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { formatDateTime, formatTRY } from "../../api/format";
import Button from "../../components/Button";
import ErrorBanner from "../../components/ErrorBanner";
import Page from "../../components/Page";
import Spinner from "../../components/Spinner";
import { notifyUnreadChanged } from "../../components/NotificationBell";
import useLoad from "./useLoad";
import "./a.css";

const KIND_LABEL = { booking: "Booking", cancellation: "Cancellation", alert: "Price alert", waitlist: "Waiting list", general: "Message" };

/** Where a notification leads (the pages of the other parts). */
function linkFor(n) {
  if (n.kind === "waitlist") return { to: "/waitlist", label: "Open waiting list" };
  if (n.kind === "alert") return { to: "/alerts", label: "Open price alerts" };
  if (n.booking_id) return { to: `/bookings/${n.booking_id}`, label: "Open reservation" };
  return null;
}

export default function NotificationsPage() {
  const [unreadOnly, setUnreadOnly] = useState(false);
  const { data, error, loading, reload } = useLoad("/notifications", unreadOnly ? { unread: 1 } : null);
  const [actionError, setActionError] = useState(null);

  const markRead = async (n) => {
    if (n.is_read) return;
    try {
      await api.post(`/notifications/${n.notification_id}/read`);
      notifyUnreadChanged();
      reload();
    } catch (err) {
      setActionError(err);
    }
  };
  const markAll = async () => {
    try {
      await api.post("/notifications/read-all");
      notifyUnreadChanged();
      reload();
    } catch (err) {
      setActionError(err);
    }
  };

  const items = data?.items ?? [];
  return (
    <Page title="Notifications" actions={
      <div className="a-actions">
        <Button variant="secondary" onClick={() => setUnreadOnly(!unreadOnly)}>{unreadOnly ? "Show all" : "Unread only"}</Button>
        <Button variant="secondary" onClick={markAll} disabled={!items.some((n) => !n.is_read)}>Mark all as read</Button>
      </div>}>
      <ErrorBanner error={error || actionError} onClose={actionError ? () => setActionError(null) : null} />
      {loading ? <Spinner /> : items.length === 0 ? (
        <div className="empty">{unreadOnly ? "No unread notifications." : "You have no notifications yet."}</div>
      ) : (
        <div className="a-list">
          {items.map((n) => {
            const link = linkFor(n);
            return (
              <div key={n.notification_id} className={`a-notif${n.is_read ? "" : " unread"}`} onClick={() => markRead(n)}>
                <span className="dot" />
                <div className="body">
                  <div className="t">{n.title}</div>
                  <div>{n.message}</div>
                  <div className="meta">
                    <span>{KIND_LABEL[n.kind]}</span>
                    <span>{formatDateTime(n.created_at)}</span>
                    {n.matched_price && <span>Price {formatTRY(n.matched_price)}</span>}
                    {n.response_deadline && <span>Answer by {formatDateTime(n.response_deadline)}</span>}
                    {link && <Link to={link.to} onClick={() => markRead(n)}>{link.label}</Link>}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </Page>
  );
}
