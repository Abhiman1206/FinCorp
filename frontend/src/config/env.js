export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.trim() || "http://localhost:8000";

export const STORAGE_KEY_API_TOKEN = "fincorp_api_token";

export const METRICS_REFRESH_INTERVAL_MS = 15000;
export const HEALTH_REFRESH_INTERVAL_MS = 12000;
