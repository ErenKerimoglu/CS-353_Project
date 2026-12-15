import { Link, useLocation } from "react-router-dom";
import { formatDate } from "../../api/format";
import DataTable from "../../components/DataTable";
import ErrorBanner from "../../components/ErrorBanner";
import Notice from "../../components/Notice";
import Page from "../../components/Page";
import Spinner from "../../components/Spinner";
import Stars from "./Stars";
import useApi from "./useApi";
import "./b.css";

const STATUS = {
  pending: ["Pending moderation", ""],
  approved: ["Approved", " b-chip-success"],
  hidden: ["Hidden", " b-chip-warning"],
};

export default function MyReviewsPage() {
  const { state } = useLocation();
  const reviews = useApi("/reviews/mine");
  return (
    <Page title="My reviews">
      {state?.created && <Notice type="success">Thank you! Your review was saved.</Notice>}
      {reviews.loading && <Spinner />}
      <ErrorBanner error={reviews.error} />
      {reviews.data && (
        <DataTable rows={reviews.data.items} rowKey="review_id"
          empty="You have not written a review yet. You can rate a trip from your past reservations."
          columns={[
            { key: "trip_code", label: "Trip", render: (r) => (
              <><Link to={`/trips/${r.trip_id}`}>{r.trip_code}</Link> {r.company_name}<br />
                <span className="muted small">{r.route_name} · {formatDate(r.departure_time)}</span></>) },
            { key: "rating", label: "Rating", render: (r) => <Stars rating={r.rating} /> },
            { key: "comment", label: "Comment", render: (r) => r.comment ?? <span className="muted">No comment</span> },
            { key: "review_date", label: "Written", render: (r) => <span className="b-nowrap">{formatDate(r.review_date)}</span> },
            { key: "moderation_status", label: "Status", render: (r) => {
              const [label, style] = STATUS[r.moderation_status];
              return <span className={`b-chip b-nowrap${style}`}>{label}</span>;
            } },
          ]} />
      )}
    </Page>
  );
}
