// <ConfirmDialog open={show} title="Cancel reservation?" message="All tickets will be cancelled."
//   confirmLabel="Cancel reservation" danger busy={busy}
//   onConfirm={doCancel} onCancel={() => setShow(false)}>
//   {optional extra content, e.g. a refund table or a reason input}
// </ConfirmDialog>
import Button from "./Button";

export default function ConfirmDialog({ open, title, message = null, confirmLabel = "Confirm", cancelLabel = "Back",
  danger = false, busy = false, onConfirm, onCancel, children }) {
  if (!open) return null;
  return (
    <div className="modal-backdrop" onClick={busy ? undefined : onCancel}>
      <div className="modal" role="dialog" aria-modal="true" onClick={(e) => e.stopPropagation()}>
        <h2>{title}</h2>
        {message && <p>{message}</p>}
        {children}
        <div className="modal-actions">
          <Button variant="secondary" onClick={onCancel} disabled={busy}>{cancelLabel}</Button>
          <Button variant={danger ? "danger" : "primary"} onClick={onConfirm} loading={busy}>{confirmLabel}</Button>
        </div>
      </div>
    </div>
  );
}
