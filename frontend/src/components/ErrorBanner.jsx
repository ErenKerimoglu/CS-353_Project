// <ErrorBanner error={err} onClose={() => setErr(null)} />
// `error` may be an ApiErrorObj (from api/client.js), an Error, a string or null (renders nothing).
export default function ErrorBanner({ error, onClose = null }) {
  if (!error) return null;
  const message = typeof error === "string" ? error : error.message;
  return (
    <div className="banner banner-error" role="alert">
      <span>{message}</span>
      {onClose && <button className="banner-close" onClick={onClose} aria-label="close">×</button>}
    </div>
  );
}
