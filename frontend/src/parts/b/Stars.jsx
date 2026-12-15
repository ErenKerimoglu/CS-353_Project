// <Stars rating={4} />  read-only stars; screen readers hear "4 out of 5"
export default function Stars({ rating }) {
  const full = Math.round(rating);
  return (
    <span className="b-stars" role="img" aria-label={`${rating} out of 5`}>
      {"★".repeat(full)}<span className="b-stars-empty">{"★".repeat(5 - full)}</span>
    </span>
  );
}
