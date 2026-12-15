// <FormField label="E-mail" error={errors.email} hint="We never share it">
//   <input type="email" value={email} onChange={e => setEmail(e.target.value)} />
// </FormField>
export default function FormField({ label, error = null, hint = null, children }) {
  return (
    <label className={`field${error ? " field-error" : ""}`}>
      {label && <span className="field-label">{label}</span>}
      {children}
      {error ? <span className="field-msg error">{error}</span> : hint ? <span className="field-msg">{hint}</span> : null}
    </label>
  );
}
