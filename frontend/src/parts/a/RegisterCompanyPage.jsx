import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import Button from "../../components/Button";
import ErrorBanner from "../../components/ErrorBanner";
import FormField from "../../components/FormField";
import Notice from "../../components/Notice";
import { passwordProblem } from "./RegisterCustomerPage";
import "./a.css";

const EMPTY = { company_name: "", tax_number: "", email: "", password: "", password2: "", street: "", city: "",
  country: "Turkey", website: "", phone_number: "" };

export default function RegisterCompanyPage() {
  const [f, setF] = useState(EMPTY);
  const [errors, setErrors] = useState({});
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    const errs = { password: passwordProblem(f.password) };
    if (f.password2 !== f.password) errs.password2 = "The passwords do not match.";
    if (!/^\d{10}$/.test(f.tax_number.replace(/\s/g, ""))) errs.tax_number = "10 digits.";
    setErrors(errs);
    if (Object.values(errs).some(Boolean)) return;
    setBusy(true);
    setError(null);
    try {
      const { password2, ...body } = f;
      await api.post("/auth/register/company", body);
      setDone(true);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  if (done) {
    return (
      <div className="auth-card a-wide">
        <h1>Registration received</h1>
        <Notice type="success">
          <span><b>{f.company_name}</b> is registered. Your account will be active after an administrator approves it.</span>
        </Notice>
        <p className="muted">You can sign in with <b>{f.email.trim().toLowerCase()}</b> once the approval is given.</p>
        <Link to="/login">Back to sign in</Link>
      </div>
    );
  }

  return (
    <div className="auth-card a-wide">
      <h1>Register your transportation company</h1>
      <p className="muted">Publish routes, trips and prices. An administrator checks every new company.</p>
      <ErrorBanner error={error} />
      <form className="form" onSubmit={submit} noValidate>
        <div className="a-grid2">
          <FormField label="Company name"><input value={f.company_name} onChange={set("company_name")} required maxLength={120} /></FormField>
          <FormField label="Tax number" error={errors.tax_number}><input inputMode="numeric" value={f.tax_number} onChange={set("tax_number")} required maxLength={12} /></FormField>
        </div>
        <FormField label="Street"><input value={f.street} onChange={set("street")} maxLength={120} /></FormField>
        <div className="a-grid2">
          <FormField label="City"><input value={f.city} onChange={set("city")} required maxLength={60} /></FormField>
          <FormField label="Country"><input value={f.country} onChange={set("country")} required maxLength={60} /></FormField>
        </div>
        <div className="a-grid2">
          <FormField label="Website"><input value={f.website} onChange={set("website")} placeholder="example.com" maxLength={120} /></FormField>
          <FormField label="Phone (optional)"><input type="tel" value={f.phone_number} onChange={set("phone_number")} placeholder="+90…" /></FormField>
        </div>
        <FormField label="Business e-mail"><input type="email" autoComplete="username" value={f.email} onChange={set("email")} required /></FormField>
        <div className="a-grid2">
          <FormField label="Password" error={errors.password} hint="At least 8 characters with a letter and a digit">
            <input type="password" autoComplete="new-password" value={f.password} onChange={set("password")} required />
          </FormField>
          <FormField label="Repeat password" error={errors.password2}>
            <input type="password" autoComplete="new-password" value={f.password2} onChange={set("password2")} required />
          </FormField>
        </div>
        <Button type="submit" loading={busy}>Submit for approval</Button>
      </form>
      <p className="muted small">Already registered? <Link to="/login">Sign in</Link></p>
    </div>
  );
}
