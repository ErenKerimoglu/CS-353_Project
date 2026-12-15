// Part C – /book step 4 "Payment": discount code (Apply -> quote), Part E's <RedeemPoints/>, card form.
// Payments are simulated; card data is sent once with the booking and never stored.
import Button from "../../components/Button";
import FormField from "../../components/FormField";
import RedeemPoints from "../e/RedeemPoints";

export default function BookPaymentStep({
  tripIds, total, codeInput, appliedCode, codeError, applying, onCodeInput, onApply, onRemoveCode,
  onRedeem, redeemError, payCard, card, cardErrs, onCard,
}) {
  return (
    <>
      <div className="card">
        <h2>Discount code</h2>
        <div className="c-code">
          <FormField label="Code" error={codeError} hint={appliedCode ? `${appliedCode} applied` : null}>
            <input value={codeInput} onChange={(e) => onCodeInput(e.target.value.toUpperCase())}
              placeholder="e.g. STUDENT10" disabled={!!appliedCode} />
          </FormField>
          {appliedCode
            ? <Button variant="secondary" onClick={onRemoveCode}>Remove</Button>
            : <Button variant="secondary" onClick={onApply} loading={applying} disabled={!codeInput.trim()}>Apply</Button>}
        </div>
      </div>

      <RedeemPoints tripIds={tripIds} total={total ?? 0} onChange={onRedeem} />
      {redeemError && <p className="field-msg error">{redeemError}</p>}

      <div className="card">
        <h2>Card</h2>
        {!payCard ? (
          <p className="muted">Nothing to pay by card – the loyalty points cover the whole amount.</p>
        ) : (
          <div className="form">
            <div className="form-row">
              <FormField label="Payment method">
                <select value={card.method} onChange={(e) => onCard("method", e.target.value)}>
                  <option value="credit_card">Credit card</option>
                  <option value="debit_card">Debit card</option>
                </select>
              </FormField>
              <FormField label="Card holder" error={cardErrs.card_holder}>
                <input value={card.card_holder} autoComplete="cc-name" onChange={(e) => onCard("card_holder", e.target.value)} />
              </FormField>
            </div>
            <div className="form-row">
              <FormField label="Card number" error={cardErrs.card_number}>
                <input value={card.card_number} inputMode="numeric" autoComplete="cc-number" maxLength={19}
                  placeholder="4111 1111 1111 1111" onChange={(e) => onCard("card_number", e.target.value)} />
              </FormField>
              <FormField label="Expiry (MM/YY)" error={cardErrs.expiry}>
                <input value={card.expiry} autoComplete="cc-exp" maxLength={5} placeholder="12/28"
                  onChange={(e) => onCard("expiry", e.target.value)} />
              </FormField>
              <FormField label="CVC" error={cardErrs.cvc}>
                <input value={card.cvc} inputMode="numeric" autoComplete="cc-csc" maxLength={3}
                  onChange={(e) => onCard("cvc", e.target.value)} />
              </FormField>
            </div>
            <p className="muted small">Payments are simulated. Card details are not stored.</p>
          </div>
        )}
      </div>
    </>
  );
}
