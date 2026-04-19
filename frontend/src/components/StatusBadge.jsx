const VARIANT_CLASS = {
  SUCCESS: "badge-success",
  LOW: "badge-success",
  MEDIUM: "badge-warning",
  WARNING: "badge-warning",
  HIGH: "badge-danger",
  CRITICAL: "badge-danger",
  INFO: "badge-info",
};

export default function StatusBadge({ label, variant = "INFO" }) {
  const className = VARIANT_CLASS[variant] || VARIANT_CLASS.INFO;
  return <span className={`status-badge ${className}`}>{label}</span>;
}
