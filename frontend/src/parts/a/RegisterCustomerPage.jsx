import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { api } from "../../api/client";
import { homePathFor, useAuth } from "../../auth/AuthContext";
import Button from "../../components/Button";
import ErrorBanner from "../../components/ErrorBanner";
import FormField from "../../components/FormField";
import "./a.css";

const EMPTY = { email: "", password: "", password2: "", first_name: "", last_name: "", date_of_birth: "",
  gender: "", nationality: "Turkey", phone_number: "" };

/** Client-side checks; the server repeats all of them. */
export function passwordProblem(pw) {
  if (pw.length < 8) return "At least 8 characters.";
  if (!/[A-Za-z]/.test(pw) || !/\d/.test(pw)) return "Use at least one letter and one digit.";
  return null;
}

export default function RegisterCustomerPage() {
  const { user, refresh } = useAuth();
  const navigate = useNavigate();
  const [f, setF] = useState(EMPTY);
  const [errors, setErrors] = useState({});
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to={homePathFor(user)} replace />;
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const checkEmail = async () => {
    if (!f.email.includes("@")) return;
    try {
      const r = await api.get("/auth/email-taken", { email: f.email.trim() });
      setErrors((x) => ({ ...x, email: r.email_taken ? "An account with this e-mail already exists." : null }));
    } catch {
      /* the server checks again on submit */
    }
  };

  const submit = async (e) => {
    e.preventDefault();
    const errs = {};
    errs.password = passwordProblem(f.password);
    if (f.password2 !== f.password) errs.password2 = "The passwords do not match.";
    if (!f.date_of_birth) errs.date_of_birth = "Required.";
    setErrors(errs);
    if (Object.values(errs).some(Boolean)) return;
    setBusy(true);
    setError(null);
    try {
      const { password2, ...body } = f;
      await api.post("/auth/register/customer", { ...body, gender: f.gender || null });
      await refresh();
      navigate("/search", { replace: true });
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth-card a-wide">
      <h1>Create a customer account</h1>
      <p className="muted">Search and book bus, train and flight tickets.</p>
      <ErrorBanner error={error} />
      <form className="form" onSubmit={submit} noValidate>
        <div className="a-grid2">
          <FormField label="First name"><input value={f.first_name} onChange={set("first_name")} required maxLength={60} /></FormField>
          <FormField label="Last name"><input value={f.last_name} onChange={set("last_name")} required maxLength={60} /></FormField>
        </div>
        <div className="a-grid2">
          <FormField label="Date of birth" error={errors.date_of_birth}>
            <input type="date" value={f.date_of_birth} onChange={set("date_of_birth")} required />
          </FormField>
          <FormField label="Gender">
            <select value={f.gender} onChange={set("gender")}>
              <option value="">Prefer not to say</option>
              <option value="female">Female</option>
              <option value="male">Male</option>
              <option value="other">Other</option>
            </select>
          </FormField>
        </div>
        <div className="a-grid2">
          <FormField label="Nationality"><input value={f.nationality} onChange={set("nationality")} maxLength={60} /></FormField>
          <FormField label="Mobile phone" hint="With country code, e.g. +905321112233">
            <input type="tel" value={f.phone_number} onChange={set("phone_number")} required placeholder="+90…" />
          </FormField>
        </div>
        <FormField label="E-mail" error={errors.email}>
          <input type="email" autoComplete="username" value={f.email} onChange={set("email")} onBlur={checkEmail} required />
        </FormField>
        <div className="a-grid2">
          <FormField label="Password" error={errors.password} hint="At least 8 characters with a letter and a digit">
            <input type="password" autoComplete="new-password" value={f.password} onChange={set("password")} required />
          </FormField>
          <FormField label="Repeat password" error={errors.password2}>
            <input type="password" autoComplete="new-password" value={f.password2} onChange={set("password2")} required />
          </FormField>
        </div>
        <Button type="submit" loading={busy}>Create account</Button>
      </form>
      <p className="muted small">Already registered? <Link to="/login">Sign in</Link> · Transportation company? <Link to="/register/company">Register your company</Link></p>
    </div>
  );
}
