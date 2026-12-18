import { useEffect, useState } from "react";
import { api } from "../../api/client";
import { formatDate } from "../../api/format";
import { useAuth } from "../../auth/AuthContext";
import Button from "../../components/Button";
import ErrorBanner from "../../components/ErrorBanner";
import FormField from "../../components/FormField";
import Notice from "../../components/Notice";
import Page from "../../components/Page";
import Spinner from "../../components/Spinner";
import { passwordProblem } from "./RegisterCustomerPage";
import useLoad from "./useLoad";
import "./a.css";

const EDITABLE = {
  customer: ["first_name", "last_name", "gender", "nationality"],
  company: ["street", "city", "country", "website"],
  admin: ["first_name", "last_name"],
};
const LABELS = { first_name: "First name", last_name: "Last name", gender: "Gender", nationality: "Nationality",
  street: "Street", city: "City", country: "Country", website: "Website" };

function ProfileForm({ profile, onSaved }) {
  const { refresh } = useAuth();
  const fields = EDITABLE[profile.role];
  const [f, setF] = useState(() => Object.fromEntries(fields.map((k) => [k, profile[k] ?? ""])));
  const [msg, setMsg] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const save = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setMsg(null);
    try {
      const p = await api.patch("/account", { ...f, gender: f.gender || null });
      onSaved(p);
      await refresh();                                  // the name in the nav bar may have changed
      setMsg("Your profile has been saved.");
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="card form" onSubmit={save}>
      <h2>Profile</h2>
      <ErrorBanner error={error} />
      <Notice type="success">{msg}</Notice>
      <div className="a-grid2">
        <FormField label="E-mail"><input value={profile.email} disabled /></FormField>
        {profile.role === "customer" && <FormField label="Date of birth"><input value={formatDate(profile.date_of_birth)} disabled /></FormField>}
        {profile.role === "company" && <FormField label="Company name"><input value={profile.company_name} disabled /></FormField>}
        {profile.role === "company" && <FormField label="Tax number"><input value={profile.tax_number} disabled /></FormField>}
        {profile.role === "admin" && <FormField label="Administrator level"><input value={profile.admin_level} disabled /></FormField>}
        {fields.map((k) => (
          <FormField key={k} label={LABELS[k]}>
            {k === "gender" ? (
              <select value={f.gender} onChange={(e) => setF({ ...f, gender: e.target.value })}>
                <option value="">Prefer not to say</option>
                <option value="female">Female</option>
                <option value="male">Male</option>
                <option value="other">Other</option>
              </select>
            ) : (
              <input value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} />
            )}
          </FormField>
        ))}
      </div>
      <div><Button type="submit" loading={busy}>Save profile</Button></div>
    </form>
  );
}

function Phones({ profile, onSaved }) {
  const [phone, setPhone] = useState("");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const add = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onSaved(await api.post("/account/phones", { phone_number: phone }));
      setPhone("");
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };
  const remove = async (p) => {
    setError(null);
    try {
      onSaved(await api.del(`/account/phones/${encodeURIComponent(p)}`));
    } catch (err) {
      setError(err);
    }
  };

  return (
    <div className="card">
      <h2>Phone numbers</h2>
      <ErrorBanner error={error} onClose={() => setError(null)} />
      {profile.phones.length === 0 ? <p className="muted">No phone number yet.</p> : (
        <ul className="a-phones">
          {profile.phones.map((p) => (
            <li key={p}><span>{p}</span><Button variant="link" onClick={() => remove(p)}>Remove</Button></li>
          ))}
        </ul>
      )}
      <form className="a-inline" onSubmit={add}>
        <FormField label="Add a phone number"><input type="tel" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="+905321112233" /></FormField>
        <Button type="submit" variant="secondary" loading={busy} disabled={!phone}>Add</Button>
      </form>
    </div>
  );
}

function PasswordForm() {
  const [f, setF] = useState({ old_password: "", new_password: "", repeat: "" });
  const [error, setError] = useState(null);
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setError(null);
    setMsg(null);
    const problem = passwordProblem(f.new_password) || (f.repeat !== f.new_password ? "The new passwords do not match." : null);
    if (problem) return setError(problem);
    setBusy(true);
    try {
      await api.post("/account/password", { old_password: f.old_password, new_password: f.new_password });
      setF({ old_password: "", new_password: "", repeat: "" });
      setMsg("Your password has been changed.");
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="card form" onSubmit={submit}>
      <h2>Change password</h2>
      <ErrorBanner error={error} />
      <Notice type="success">{msg}</Notice>
      <div className="a-grid2">
        <FormField label="Current password"><input type="password" autoComplete="current-password" value={f.old_password} onChange={(e) => setF({ ...f, old_password: e.target.value })} /></FormField>
        <FormField label="New password"><input type="password" autoComplete="new-password" value={f.new_password} onChange={(e) => setF({ ...f, new_password: e.target.value })} /></FormField>
        <FormField label="Repeat new password"><input type="password" autoComplete="new-password" value={f.repeat} onChange={(e) => setF({ ...f, repeat: e.target.value })} /></FormField>
      </div>
      <div><Button type="submit" loading={busy} disabled={!f.old_password || !f.new_password}>Change password</Button></div>
    </form>
  );
}

export default function AccountPage() {
  const { data, error, loading } = useLoad("/account");
  const [profile, setProfile] = useState(null);
  useEffect(() => setProfile(data), [data]);

  if (loading || (!profile && !error)) return <Spinner />;
  if (error) return <Page title="My account"><ErrorBanner error={error} /></Page>;
  return (
    <Page title="My account">
      <p className="muted">Member since {formatDate(profile.registration_date)}</p>
      <ProfileForm profile={profile} onSaved={setProfile} />
      {profile.role !== "admin" && <Phones profile={profile} onSaved={setProfile} />}
      <PasswordForm />
    </Page>
  );
}
