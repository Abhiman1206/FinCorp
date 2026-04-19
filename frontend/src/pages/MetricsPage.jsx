import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import ErrorAlert from "../components/ErrorAlert";
import GlassCard from "../components/GlassCard";
import LoadingState from "../components/LoadingState";
import { METRICS_REFRESH_INTERVAL_MS } from "../config/env";
import { useAuth } from "../context/AuthContext";
import { fetchMetrics } from "../services/fincorpApi";
import {
  latencyBuckets,
  parsePrometheusMetrics,
  requestTotalsByStatus,
} from "../utils/metricsParser";

export default function MetricsPage() {
  const { token } = useAuth();

  const query = useQuery({
    queryKey: ["metrics"],
    queryFn: () => fetchMetrics(token),
    refetchInterval: METRICS_REFRESH_INTERVAL_MS,
  });

  const parsed = useMemo(() => parsePrometheusMetrics(query.data || ""), [query.data]);
  const requestTotals = useMemo(() => requestTotalsByStatus(parsed), [parsed]);
  const latency = useMemo(() => latencyBuckets(parsed), [parsed]);

  return (
    <div className="page-stack">
      <GlassCard title="Operational Metrics" subtitle="Prometheus stream from /metrics">
        {query.isLoading && <LoadingState message="Fetching metrics..." />}
        <ErrorAlert error={query.error} title="Metrics unavailable" />

        <div className="charts-grid">
          <section className="chart-card">
            <h4>HTTP Requests by Status</h4>
            <ResponsiveContainer width="100%" height={280}>
              <BarChart data={requestTotals}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.15)" />
                <XAxis dataKey="status" stroke="#d9e5ff" />
                <YAxis stroke="#d9e5ff" />
                <Tooltip />
                <Bar dataKey="total" fill="#56d1ff" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </section>

          <section className="chart-card">
            <h4>Latency Histogram Buckets</h4>
            <ResponsiveContainer width="100%" height={280}>
              <LineChart data={latency}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.15)" />
                <XAxis dataKey="bucket" stroke="#d9e5ff" />
                <YAxis stroke="#d9e5ff" />
                <Tooltip />
                <Line type="monotone" dataKey="count" stroke="#8d7eff" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </section>
        </div>
      </GlassCard>
    </div>
  );
}
