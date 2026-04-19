export default function StatTile({ label, value, helper, tone = "default" }) {
  return (
    <article className={`stat-tile stat-tile-${tone}`}>
      <p className="stat-label">{label}</p>
      <p className="stat-value">{value}</p>
      {helper && <p className="stat-helper">{helper}</p>}
    </article>
  );
}
