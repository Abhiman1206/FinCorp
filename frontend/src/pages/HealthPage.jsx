import { useQueries } from "@tanstack/react-query";

import ErrorAlert from "../components/ErrorAlert";
import GlassCard from "../components/GlassCard";
import LoadingState from "../components/LoadingState";
import StatusBadge from "../components/StatusBadge";
import { HEALTH_REFRESH_INTERVAL_MS } from "../config/env";
import { useAuth } from "../context/AuthContext";
import { fetchHealth } from "../services/fincorpApi";

const CHECKS = [
  { key: "live", path: "/health/live", label: "Liveness" },
  { key: "ready", path: "/health/ready", label: "Readiness" },
  { key: "db", path: "/health/db", label: "Database" },
  { key: "cache", path: "/health/cache", label: "Cache" },
];

export default function HealthPage() {
  const { token } = useAuth();

  const results = useQueries({
    queries: CHECKS.map((check) => ({
      queryKey: ["health", check.key],
      queryFn: () => fetchHealth(check.path, token),
      refetchInterval: HEALTH_REFRESH_INTERVAL_MS,
    })),
  });

  const firstError = results.find((item) => item.error)?.error;
  const anyLoading = results.some((item) => item.isLoading);

  return (
    <div className="page-stack">
      <GlassCard title="System Health" subtitle="Live readiness diagnostics">
        {anyLoading && <LoadingState message="Running health checks..." />}
        <ErrorAlert error={firstError} title="Health check failed" />

        <div className="status-grid">
          {CHECKS.map((check, index) => {
            const data = results[index].data;
            const state = data?.status || "unknown";
            const variant = state === "ready" || state === "ok" ? "SUCCESS" : "HIGH";
            return (
              <article key={check.key} className="status-card">
                <header>
                  <h4>{check.label}</h4>
                  <StatusBadge label={state.toUpperCase()} variant={variant} />
                </header>
                <p>Endpoint: {check.path}</p>
              </article>
            );
          })}
        </div>
      </GlassCard>
    </div>
  );
}
