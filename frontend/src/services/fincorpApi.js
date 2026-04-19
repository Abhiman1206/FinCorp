import { apiFetch, ApiError } from "./apiClient";

export const PROPERTY_TYPES = ["RESIDENTIAL", "COMMERCIAL", "INDUSTRIAL"];

export const PROPERTY_SUBTYPES_BY_TYPE = {
  RESIDENTIAL: ["APARTMENT", "VILLA", "INDEPENDENT_HOUSE", "PLOT"],
  COMMERCIAL: ["SHOP"],
  INDUSTRIAL: ["WAREHOUSE"],
};

export const LEGAL_STATUS = ["CLEAR", "SUSPECTED_ENCUMBRANCE", "DISPUTED"];
export const OCCUPANCY_STATUS = ["SELF_OCCUPIED", "RENTED", "VACANT"];
export const TENURE_TYPES = ["FREEHOLD", "LEASEHOLD"];
export const STRESS_SCENARIOS = [
  "BASELINE",
  "RATE_HIKE",
  "PRICE_CORRECTION",
  "LIQUIDITY_FREEZE",
];

export async function validateApiKey(token) {
  try {
    await apiFetch(`/v2/collateral/valuate/batch/${crypto.randomUUID()}`, { token });
    return true;
  } catch (error) {
    if (error instanceof ApiError) {
      if (error.status === 404 || error.status === 200) {
        return true;
      }
      if (error.status === 401) {
        return false;
      }
    }
    throw error;
  }
}

export function submitValuation(payload, token) {
  return apiFetch("/v1/collateral/valuate", {
    method: "POST",
    token,
    body: payload,
  });
}

export function fetchValuation(requestId, token) {
  return apiFetch(`/v1/collateral/valuate/${requestId}`, {
    token,
  });
}

export function submitBatch(payload, token) {
  return apiFetch("/v2/collateral/valuate/batch", {
    method: "POST",
    token,
    body: payload,
  });
}

export function fetchBatchStatus(batchId, token) {
  return apiFetch(`/v2/collateral/valuate/batch/${batchId}`, {
    token,
  });
}

export function fetchHealth(path, token) {
  return apiFetch(path, {
    token,
  });
}

export function fetchMetrics(token) {
  return apiFetch("/metrics", {
    token,
    expectText: true,
  });
}
