import { useState } from "react";
import { api } from "../../../api/client";
import { formatDate, formatDateTime } from "../../../api/format";
import Button from "../../../components/Button";
import DataTable from "../../../components/DataTable";
import ErrorBanner from "../../../components/ErrorBanner";
import Page from "../../../components/Page";
import Spinner from "../../../components/Spinner";
import useLoad from "../useLoad";
import Tabs from "./Tabs";
import "../a.css";

const stars = (n) => "★".repeat(n) + "☆".repeat(5 - n);

export default function AdminReviews() {
  const [status, setStatus] = useState("unmoderated");
  const { data, error, loading, reload } = useLoad("/admin/reviews", { status });
  const [actionError, setActionError] = useState(null);
  const [busyId, setBusyId] = useState(null);

  const moderate = async (r, action) => {
    setBusyId(r.review_id);
    setActionError(null);
    try {
      await api.post(`/admin/reviews/${r.review_id}/moderate`, { action });
      reload();
    } catch (err) {
      setActionError(err);
    } finally {
      setBusyId(null);
    }
  };

  const columns = [
    { key: "review", label: "Review", render: (r) => (
      <div className="a-review">
        <span className="a-stars" title={`${r.rating} of 5`}>{stars(r.rating)}</span>
        <span>{r.comment || <i className="muted">no comment</i>}</span>
        <span className="muted small">{r.customer_name} · {formatDate(r.review_date)}</span>
      </div>) },
    { key: "trip", label: "Trip", render: (r) => <>{r.trip_code}<div className="muted small">{r.company_name} · {formatDate(r.departure_time)}</div></> },
  ];
  if (status === "unmoderated") {
    columns.push({ key: "act", label: "", align: "right", render: (r) => (
      <div className="a-actions" style={{ justifyContent: "flex-end" }}>
        <Button loading={busyId === r.review_id} onClick={() => moderate(r, "approved")}>Approve</Button>
        <Button variant="danger" disabled={busyId === r.review_id} onClick={() => moderate(r, "hidden")}>Hide</Button>
      </div>) });
  } else {
    columns.push({ key: "mod", label: "Decision", render: (r) => <>{formatDateTime(r.moderated_at)}<div className="muted small">by {r.moderated_by_name}</div></> });
    columns.push({ key: "act", label: "", align: "right", render: (r) => (
      <Button variant="secondary" loading={busyId === r.review_id}
        onClick={() => moderate(r, r.moderation_action === "hidden" ? "approved" : "hidden")}>
        {r.moderation_action === "hidden" ? "Show again" : "Hide"}
      </Button>) });
  }

  return (
    <Page title="Review moderation">
      <p className="muted">Hidden reviews are not shown to customers and do not count in a company's rating.</p>
      <Tabs value={status} onChange={setStatus} tabs={[["unmoderated", "To moderate"], ["approved", "Approved"], ["hidden", "Hidden"]]} />
      <ErrorBanner error={error || actionError} />
      {loading ? <Spinner /> : (
        <DataTable rows={data?.items ?? []} rowKey="review_id" columns={columns}
          empty={status === "unmoderated" ? "No reviews are waiting for moderation." : "No reviews here."} />
      )}
    </Page>
  );
}
