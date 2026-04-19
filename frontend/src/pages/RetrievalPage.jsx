import { useState } from "react";

import ErrorAlert from "../components/ErrorAlert";
import GlassCard from "../components/GlassCard";
import LoadingState from "../components/LoadingState";
import ValuationResultPanel from "../components/ValuationResultPanel";
import { useAuth } from "../context/AuthContext";
import { fetchValuation } from "../services/fincorpApi";

export default function RetrievalPage() {
  const { token } = useAuth();
  const [requestId, setRequestId] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleLookup = async (event) => {
    event.preventDefault();
    setLoading(true);
    setError(null);

    try {
      const response = await fetchValuation(requestId.trim(), token);
      setResult(response);
    } catch (err) {
      setResult(null);
      setError(err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="page-stack">
      <GlassCard title="Retrieve Previous Valuation" subtitle="Lookup by request ID (retention-limited)">
        <form className="grid-form two-col" onSubmit={handleLookup}>
          <div className="form-field span-2">
            <label htmlFor="request-id">Request ID</label>
            <input
              id="request-id"
              value={requestId}
              onChange={(event) => setRequestId(event.target.value)}
              required
              placeholder="e.g. 0f31f92d-0a0d-44e4-80f7-780de6f4f40a"
            />
          </div>
          <button type="submit" className="btn-primary span-2" disabled={loading}>
            Fetch valuation
          </button>
        </form>
        {loading && <LoadingState message="Loading retained valuation..." />}
        <ErrorAlert error={error} title="Lookup failed" />
      </GlassCard>

      {result && <ValuationResultPanel result={result} />}
    </div>
  );
}
