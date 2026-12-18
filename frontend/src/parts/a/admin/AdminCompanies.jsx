import { useState } from "react";
import { api } from "../../../api/client";
import { formatDate } from "../../../api/format";
import Button from "../../../components/Button";
import ConfirmDialog from "../../../components/ConfirmDialog";
import DataTable from "../../../components/DataTable";
import ErrorBanner from "../../../components/ErrorBanner";
import Notice from "../../../components/Notice";
import Page from "../../../components/Page";
import Spinner from "../../../components/Spinner";
import useLoad from "../useLoad";
import Tabs from "./Tabs";
import "../a.css";

export default function AdminCompanies() {
  const [status, setStatus] = useState("pending");
  const { data, error, loading, reload } = useLoad("/admin/companies", { status });
  const [confirm, setConfirm] = useState(null);          // {company, action}
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState(null);
  const [msg, setMsg] = useState(null);

  const run = async () => {
    setBusy(true);
    setActionError(null);
    try {
      await api.post(`/admin/companies/${confirm.company.user_id}/${confirm.action}`);
      setMsg(`${confirm.company.company_name} has been ${confirm.action === "approve" ? "approved" : "rejected"}.`);
      setConfirm(null);
      reload();
    } catch (err) {
      setActionError(err);
    } finally {
      setBusy(false);
    }
  };

  const columns = [
    { key: "company_name", label: "Company", render: (c) => <><b>{c.company_name}</b><div className="muted small">{c.website}</div></> },
    { key: "tax_number", label: "Tax no." },
    { key: "city", label: "City", render: (c) => `${c.city}, ${c.country}` },
    { key: "email", label: "E-mail" },
    { key: "registration_date", label: "Registered", render: (c) => formatDate(c.registration_date) },
  ];
  if (status === "pending") {
    columns.push({ key: "act", label: "", align: "right", render: (c) => (
      <div className="a-actions" style={{ justifyContent: "flex-end" }}>
        <Button onClick={() => setConfirm({ company: c, action: "approve" })}>Approve</Button>
        <Button variant="secondary" onClick={() => setConfirm({ company: c, action: "reject" })}>Reject</Button>
      </div>) });
  } else {
    columns.push({ key: "approval_date", label: status === "approved" ? "Approved" : "Rejected",
      render: (c) => <>{formatDate(c.approval_date)}<div className="muted small">by {c.decided_by}</div></> });
  }

  return (
    <Page title="Transportation companies">
      <Tabs value={status} onChange={(s) => { setStatus(s); setMsg(null); }}
        tabs={[["pending", "Waiting for approval"], ["approved", "Approved"], ["rejected", "Rejected"]]} />
      <Notice type="success">{msg}</Notice>
      <ErrorBanner error={error} />
      {loading ? <Spinner /> : (
        <DataTable rows={data?.items ?? []} rowKey="user_id" columns={columns}
          empty={status === "pending" ? "No company is waiting for approval." : "No companies here."} />
      )}
      <ConfirmDialog open={!!confirm} busy={busy} danger={confirm?.action === "reject"}
        title={confirm?.action === "approve" ? `Approve ${confirm?.company.company_name}?` : `Reject ${confirm?.company.company_name}?`}
        message={confirm?.action === "approve"
          ? "The company can sign in and publish routes and trips right away."
          : "The company will not be able to sign in. This cannot be undone."}
        confirmLabel={confirm?.action === "approve" ? "Approve" : "Reject"}
        onConfirm={run} onCancel={() => { setConfirm(null); setActionError(null); }}>
        <ErrorBanner error={actionError} />
      </ConfirmDialog>
    </Page>
  );
}
