// Bell with the number of unread notifications (shown in the nav bar for logged-in users).
// It polls every 30 s and after every page change; call notifyUnreadChanged() after marking notifications read.
import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { api } from "../api/client";

const EVENT = "mttbms:unread-changed";
export const notifyUnreadChanged = () => window.dispatchEvent(new Event(EVENT));

export default function NotificationBell() {
  const [count, setCount] = useState(0);
  const location = useLocation();

  useEffect(() => {
    let live = true;
    const load = () => api.get("/notifications/unread-count").then((r) => live && setCount(r.count)).catch(() => {});
    load();
    const timer = setInterval(load, 30000);
    window.addEventListener(EVENT, load);
    return () => {
      live = false;
      clearInterval(timer);
      window.removeEventListener(EVENT, load);
    };
  }, [location.pathname]);

  return (
    <Link to="/notifications" className="bell" title={`${count} unread notification${count === 1 ? "" : "s"}`} aria-label="Notifications">
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
        <path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9" /><path d="M13.7 21a2 2 0 0 1-3.4 0" />
      </svg>
      {count > 0 && <span className="count">{count > 99 ? "99+" : count}</span>}
    </Link>
  );
}
