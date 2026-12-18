import { useState } from "react";
import { api } from "../../../api/client";
import { formatDate } from "../../../api/format";
import { useAuth } from "../../../auth/AuthContext";
import Button from "../../../components/Button";
import ConfirmDialog from "../../../components/ConfirmDialog";
import DataTable from "../../../components/DataTable";
import ErrorBanner from "../../../components/ErrorBanner";
import FormField from "../../../components/FormField";
import Notice from "../../../components/Notice";
import Page from "../../../components/Page";
import Spinner from "../../../components/Spinner";
import { passwordProblem } from "../RegisterCustomerPage";
import useLoad from "../useLoad";
import "../a.css";

function CreateAdmin({ onCreated }) {
  const EMPTY = { first_name: "", last_name: "", email: "", password: "", admin_level: 1 };
  const [f, setF] = useState(EMPTY);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    const problem = passwordProblem(f.password);
    if (problem) return setError(`Password: ${problem}`);
    setBusy(true);
    setError(null);
    try {
      await api.post("/admin/admins", { ...f, admin_level: Number(f.admin_level) });
      onCreated(`${f.first_name} ${f.last_name} can now sign in as an administrator.`);
      setF(EMPTY);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="card form" onSubmit={submit}>
      <h2>Create an administrator</h2>
      <p className="muted small">Administrators cannot register themselves. Only level-3 administrators can create them.</p>
      <ErrorBanner error={error} />
      <div className="a-grid2">
        <FormField label="First name"><input value={f.first_name} onChange={set("first_name")} required /></FormField>
        <FormField label="Last name"><input value={f.last_name} onChange={set("last_name")} required /></FormField>
        <FormField label="E-mail"><input type="email" value={f.email} onChange={set("email")} required /></FormField>
        <FormField label="Initial password"><input type="password" autoComplete="new-password" value={f.password} onChange={set("password")} required /></FormField>
        <FormField label="Level">
          <select value={f.admin_level} onChange={set("admin_level")}>
            <option value={1}>1 – moderator</option><option value={2}>2 – operations</option><option value={3}>3 – full access</option>
          </select>
        </FormField>
      </div>
      <div><Button type="submit" loading={busy}>Create administrator</Button></div>
    </form>
  );
}

export default function AdminUsers() {
  const { user } = useAuth();
  const [filters, setFilters] = useState({ q: "", role: "", status: "" });
  const [query, setQuery] = useState({});
  const { data, error, loading, reload } = useLoad("/admin/users", query);
  const [confirm, setConfirm] = useState(null);           // {user, action}
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState(null);
  const [msg, setMsg] = useState(null);

  const search = (e) => {
    e.preventDefault();
    setQuery({ ...filters });
  };

  const run = async () => {
    setBusy(true);
    setActionError(null);
    try {
      await api.post(`/admin/users/${confirm.user.user_id}/${confirm.action}`);
      setMsg(`${confirm.user.display_name} has been ${confirm.action === "suspend" ? "suspended" : "reactivated"}.`);
      setConfirm(null);
      reload();
    } catch (err) {
      setActionError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Page title="User accounts">
      <form className="card form-row" onSubmit={search} style={{ alignItems: "end" }}>
        <FormField label="Search by name or e-mail"><input value={filters.q} onChange={(e) => setFilters({ ...filters, q: e.target.value })} placeholder="e.g. jane" /></FormField>
        <FormField label="Role">
          <select value={filters.role} onChange={(e) => setFilters({ ...filters, role: e.target.value })}>
            <option value="">All roles</option><option value="customer">Customers</option><option value="company">Companies</option><option value="admin">Administrators</option>
          </select>
        </FormField>
        <FormField label="Status">
          <select value={filters.status} onChange={(e) => setFilters({ ...filters, status: e.target.value })}>
            <option value="">Any status</option><option value="active">Active</option><option value="pending">Pending</option><option value="suspended">Suspended</option>
          </select>
        </FormField>
        <div><Button type="submit">Search</Button></div>
      </form>
      <Notice type="success">{msg}</Notice>
      <ErrorBanner error={error} />
      {loading ? <Spinner /> : (
        <DataTable rows={data?.items ?? []} rowKey="user_id" empty="No accounts match the search."
          columns={[
            { key: "display_name", label: "Name", render: (u) => <><b>{u.display_name}</b><div className="muted small">{u.email}</div></> },
            { key: "role", label: "Role", render: (u) => u.role + (u.admin_level ? ` (level ${u.admin_level})` : "") },
            { key: "account_status", label: "Status", render: (u) => <span className={`a-chip ${u.account_status}`}>{u.account_status}</span> },
            { key: "registration_date", label: "Registered", render: (u) => formatDate(u.registration_date) },
            { key: "act", label: "", align: "right", render: (u) => u.user_id === user.user_id ? <span className="muted small">you</span>
              : u.account_status === "active" ? <Button variant="secondary" onClick={() => setConfirm({ user: u, action: "suspend" })}>Suspend</Button>
              : u.account_status === "suspended" ? <Button variant="secondary" onClick={() => setConfirm({ user: u, action: "reactivate" })}>Reactivate</Button>
              : <span className="muted small">awaiting approval</span> },
          ]} />
      )}
      <CreateAdmin onCreated={(m) => { setMsg(m); reload(); }} />
      <ConfirmDialog open={!!confirm} busy={busy} danger={confirm?.action === "suspend"}
        title={`${confirm?.action === "suspend" ? "Suspend" : "Reactivate"} ${confirm?.user.display_name}?`}
        message={confirm?.action === "suspend"
          ? "The user is signed out immediately and cannot sign in until the account is reactivated. Bookings and data are kept."
          : "The user can sign in again."}
        confirmLabel={confirm?.action === "suspend" ? "Suspend" : "Reactivate"}
        onConfirm={run} onCancel={() => { setConfirm(null); setActionError(null); }}>
        <ErrorBanner error={actionError} />
      </ConfirmDialog>
    </Page>
  );
}
