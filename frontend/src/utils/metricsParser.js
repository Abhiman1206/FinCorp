function parseLabels(input) {
  if (!input) {
    return {};
  }

  const labels = {};
  const pairs = input.split(",");

  for (const pair of pairs) {
    const [rawKey, rawValue] = pair.split("=");
    if (!rawKey || !rawValue) {
      continue;
    }

    labels[rawKey.trim()] = rawValue.trim().replace(/^"|"$/g, "");
  }

  return labels;
}

export function parsePrometheusMetrics(metricsText) {
  const records = [];
  const lines = metricsText.split(/\r?\n/);

  for (const line of lines) {
    if (!line || line.startsWith("#")) {
      continue;
    }

    const metricMatch = line.match(/^([a-zA-Z_:][a-zA-Z0-9_:]*)(\{([^}]*)\})?\s+(.+)$/);
    if (!metricMatch) {
      continue;
    }

    const [, name, , labelsRaw, valueRaw] = metricMatch;
    const value = Number.parseFloat(valueRaw);
    if (Number.isNaN(value)) {
      continue;
    }

    records.push({
      name,
      labels: parseLabels(labelsRaw),
      value,
    });
  }

  return records;
}

export function requestTotalsByStatus(records) {
  const entries = records.filter((entry) => entry.name === "fincorp_http_requests_total");
  const grouped = new Map();

  for (const entry of entries) {
    const status = entry.labels.status_code || "unknown";
    grouped.set(status, (grouped.get(status) || 0) + entry.value);
  }

  return [...grouped.entries()].map(([status, total]) => ({
    status,
    total,
  }));
}

export function latencyBuckets(records) {
  const entries = records.filter(
    (entry) => entry.name === "fincorp_http_request_latency_seconds_bucket",
  );

  const grouped = new Map();

  for (const entry of entries) {
    const bucket = entry.labels.le || "inf";
    grouped.set(bucket, (grouped.get(bucket) || 0) + entry.value);
  }

  const sortedBuckets = [...grouped.entries()].sort((a, b) => {
    if (a[0] === "+Inf") {
      return 1;
    }
    if (b[0] === "+Inf") {
      return -1;
    }
    return Number(a[0]) - Number(b[0]);
  });

  return sortedBuckets.map(([bucket, count]) => ({
    bucket,
    count,
  }));
}
