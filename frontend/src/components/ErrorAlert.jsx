import StatusBadge from "./StatusBadge";

export default function ErrorAlert({ error, title = "Request failed" }) {
  if (!error) {
    return null;
  }

  return (
    <div className="error-alert" role="alert">
      <div className="error-header">
        <h4>{title}</h4>
        {error.code && <StatusBadge label={error.code} variant="HIGH" />}
      </div>
      <p>{error.message || "Unexpected error."}</p>
      {error.requestId && <p className="error-meta">Request ID: {error.requestId}</p>}
      {Array.isArray(error.fieldErrors) && error.fieldErrors.length > 0 && (
        <ul className="error-list">
          {error.fieldErrors.map((fieldError, index) => (
            <li key={`${fieldError.field}-${index}`}>
              {fieldError.field}: {fieldError.message}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
