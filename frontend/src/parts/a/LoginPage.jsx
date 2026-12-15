import { useState } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { homePathFor, useAuth } from "../../auth/AuthContext";
import Button from "../../components/Button";
import ErrorBanner from "../../components/ErrorBanner";
import FormField from "../../components/FormField";

export default function LoginPage() {
  const { user, login } = useAuth();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to={params.get("next") || homePathFor(user)} replace />;

  const submit = async (e) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const u = await login(email.trim(), password);
      navigate(params.get("next") || homePathFor(u), { replace: true });
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth-card">
      <h1>Sign in</h1>
      <p className="muted">Bus, train and flight tickets in one place.</p>
      <ErrorBanner error={error} />
      <form onSubmit={submit} className="form">
        <FormField label="E-mail">
          <input type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </FormField>
        <FormField label="Password">
          <input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
        </FormField>
        <Button type="submit" loading={busy}>Sign in</Button>
      </form>
      <p className="muted small">
        No account? <Link to="/register">Register as a customer</Link> · <Link to="/register/company">Register a company</Link>
      </p>
    </div>
  );
}
