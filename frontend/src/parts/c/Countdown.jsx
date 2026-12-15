// Part C – live countdown of a waiting-list offer ("1 h 42 min 05 s left").
// The API sends the remaining seconds computed by the database (offer_seconds_left), so the countdown is
// correct whatever the time zones of the database server and the browser are.
//
//   <Countdown seconds={e.offer_seconds_left} onExpire={() => reload()} />
import { useEffect, useMemo, useState } from "react";
import "./c.css";

/** milliseconds -> "1 h 42 min 05 s" */
export function formatRemaining(ms) {
  if (ms <= 0) return "expired";
  const s = Math.floor(ms / 1000);
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = String(s % 60).padStart(2, "0");
  return h ? `${h} h ${m} min ${sec} s` : `${m} min ${sec} s`;
}

/** remaining seconds (from the API) -> end time on the browser's clock */
export const endFromSeconds = (seconds) => Date.now() + Math.max(0, seconds) * 1000;

export default function Countdown({ seconds, onExpire = () => {} }) {
  const end = useMemo(() => endFromSeconds(seconds), [seconds]);
  const [now, setNow] = useState(Date.now());

  useEffect(() => {
    setNow(Date.now());
    if (end - Date.now() <= 0) return undefined;
    const t = setInterval(() => {
      const n = Date.now();
      setNow(n);
      if (end - n <= 0) {
        clearInterval(t);
        onExpire();
      }
    }, 1000);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [end]);

  const left = end - now;
  return (
    <span className={`c-countdown${left < 15 * 60 * 1000 ? " urgent" : ""}`}>
      {left > 0 ? `${formatRemaining(left)} left` : "Offer expired"}
    </span>
  );
}
