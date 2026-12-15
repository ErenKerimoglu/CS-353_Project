// <Button variant="primary|secondary|danger|link" loading={busy} onClick={...} type="submit">Save</Button>
export default function Button({ variant = "primary", loading = false, disabled = false, type = "button", children, ...rest }) {
  return (
    <button type={type} className={`btn btn-${variant}`} disabled={disabled || loading} {...rest}>
      {loading ? "Please wait…" : children}
    </button>
  );
}
