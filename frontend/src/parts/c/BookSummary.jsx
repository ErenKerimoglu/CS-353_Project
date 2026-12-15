// Part C – price summary box next to the /book steps (subtotal, discount, points, amount to pay).
import Spinner from "../../components/Spinner";
import { formatTRY } from "../../api/format";
import { amountToPay } from "./bookingState";

export default function BookSummary({ quote, appliedCode, redeem, passengers, segments }) {
  return (
    <aside className="card c-summary">
      <h2>Summary</h2>
      {!quote ? <Spinner label="Calculating price…" /> : (
        <dl className="c-kv">
          <dt>Tickets</dt><dd>{passengers * segments}</dd>
          <dt>Subtotal</dt><dd>{formatTRY(quote.subtotal)}</dd>
          {quote.discount_amount > 0 && <><dt>Discount {appliedCode}</dt><dd>− {formatTRY(quote.discount_amount)}</dd></>}
          <dt>Total</dt><dd>{formatTRY(quote.total_price)}</dd>
          {redeem && <><dt>Points</dt><dd>− {formatTRY(redeem.value)}</dd></>}
          <dt className="c-total">To pay</dt><dd className="c-total">{formatTRY(amountToPay(quote.total_price, redeem))}</dd>
        </dl>
      )}
      <p className="muted small" style={{ marginBottom: 0 }}>
        Seats are checked again when you confirm; a seat taken in the meantime is reported.
      </p>
    </aside>
  );
}
