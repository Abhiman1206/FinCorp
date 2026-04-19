import { useState } from "react";
import { Navigate } from "react-router-dom";

import ErrorAlert from "../components/ErrorAlert";
import GlassCard from "../components/GlassCard";
import LoadingState from "../components/LoadingState";
import { useAuth } from "../context/AuthContext";

export default function LoginPage() {
  const { login, isAuthenticated } = useAuth();
  const [apiKey, setApiKey] = useState("");
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  if (isAuthenticated) {
    return <Navigate to="/valuate" replace />;
  }

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError(null);
    setLoading(true);

    try {
      const success = await login(apiKey);
      if (!success) {
        setError({
          message: "Invalid API key. Check your token and try again.",
          code: "UNAUTHORIZED",
        });
      }
    } catch {
      setError({
        message: "Unable to validate API key right now.",
        code: "DEPENDENCY_OUTAGE",
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-screen">
      <GlassCard
        className="auth-card"
        title="FinCorp Frontend Access"
        subtitle="Authenticate with your API key"
      >
        <p className="auth-copy">
          This frontend is connected to protected backend routes. Enter your API key to begin.
        </p>

        <form onSubmit={handleSubmit} className="auth-form">
          <label htmlFor="api-key">API Key</label>
          <input
            id="api-key"
            type="password"
            required
            value={apiKey}
            onChange={(event) => setApiKey(event.target.value)}
            placeholder="Paste bearer API key"
          />
          <button type="submit" className="btn-primary" disabled={loading}>
            {loading ? "Validating..." : "Login"}
          </button>
        </form>

        {loading && <LoadingState message="Checking credentials..." />}
        <ErrorAlert error={error} title="Authentication failed" />
      </GlassCard>
    </div>
  );
}
