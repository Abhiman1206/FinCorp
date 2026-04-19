import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";

import ErrorAlert from "../components/ErrorAlert";
import GlassCard from "../components/GlassCard";
import LoadingState from "../components/LoadingState";
import StatusBadge from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import {
  PROPERTY_SUBTYPES_BY_TYPE,
  PROPERTY_TYPES,
  STRESS_SCENARIOS,
  fetchBatchStatus,
  submitBatch,
} from "../services/fincorpApi";

function buildDefaultItem(index) {
  return {
    id: crypto.randomUUID(),
    coordinates: { lat: 18.5204 + index * 0.001, lng: 73.8567 + index * 0.001 },
    property_type: "RESIDENTIAL",
    property_subtype: "APARTMENT",
    carpet_area_sqft: 800,
    age_years: 8,
    caller_reference_id: `batch-${index}`,
  };
}

export default function BatchPage() {
  const { token } = useAuth();
  const [items, setItems] = useState([buildDefaultItem(1)]);
  const [stressScenario, setStressScenario] = useState("BASELINE");
  const [submitError, setSubmitError] = useState(null);
  const [submitLoading, setSubmitLoading] = useState(false);
  const [batchResponse, setBatchResponse] = useState(null);
  const [trackingBatchId, setTrackingBatchId] = useState("");

  const batchStatusQuery = useQuery({
    queryKey: ["batch-status", trackingBatchId],
    queryFn: () => fetchBatchStatus(trackingBatchId, token),
    enabled: Boolean(trackingBatchId),
    refetchInterval: (query) => {
      const state = query.state.data?.state;
      if (state === "COMPLETED" || state === "FAILED") {
        return false;
      }
      return 3000;
    },
  });

  const isTrackable = Boolean(trackingBatchId);
  const totalItems = items.length;

  const canSubmit = useMemo(() => totalItems > 0 && totalItems <= 500, [totalItems]);

  const addItem = () => {
    if (items.length >= 500) {
      return;
    }
    setItems((prev) => [...prev, buildDefaultItem(prev.length + 1)]);
  };

  const removeItem = (id) => {
    setItems((prev) => prev.filter((item) => item.id !== id));
  };

  const updateItem = (id, field, value) => {
    setItems((prev) =>
      prev.map((item) => {
        if (item.id !== id) {
          return item;
        }

        if (field === "lat" || field === "lng") {
          return {
            ...item,
            coordinates: {
              ...item.coordinates,
              [field]: Number(value),
            },
          };
        }

        if (field === "property_type") {
          const nextType = value;
          const subtype = PROPERTY_SUBTYPES_BY_TYPE[nextType][0];
          return {
            ...item,
            property_type: nextType,
            property_subtype: subtype,
          };
        }

        if (["carpet_area_sqft", "age_years"].includes(field)) {
          return {
            ...item,
            [field]: Number(value),
          };
        }

        return {
          ...item,
          [field]: value,
        };
      }),
    );
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSubmitLoading(true);
    setSubmitError(null);

    try {
      const payload = {
        items: items.map((item) => ({
          coordinates: {
            lat: item.coordinates.lat,
            lng: item.coordinates.lng,
          },
          property_type: item.property_type,
          property_subtype: item.property_subtype,
          carpet_area_sqft: item.carpet_area_sqft,
          age_years: item.age_years,
          caller_reference_id: item.caller_reference_id,
        })),
        stress_scenario: stressScenario,
      };

      const response = await submitBatch(payload, token);
      setBatchResponse(response);
      setTrackingBatchId(response.batch_id);
    } catch (error) {
      setSubmitError(error);
    } finally {
      setSubmitLoading(false);
    }
  };

  return (
    <div className="page-stack">
      <GlassCard title="Batch Valuation" subtitle="Submit up to 500 items per job">
        <form className="page-stack" onSubmit={handleSubmit}>
          <div className="toolbar-row">
            <p className="muted">Items: {totalItems} / 500</p>
            <button type="button" className="btn-outline" onClick={addItem}>
              Add item
            </button>
          </div>

          <div className="batch-item-list">
            {items.map((item, index) => (
              <article key={item.id} className="batch-item-card">
                <header>
                  <h4>Item {index + 1}</h4>
                  <button type="button" className="btn-text" onClick={() => removeItem(item.id)}>
                    Remove
                  </button>
                </header>

                <div className="grid-form three-col">
                  <div className="form-field">
                    <label>Latitude</label>
                    <input
                      type="number"
                      step="0.0001"
                      value={item.coordinates.lat}
                      onChange={(event) => updateItem(item.id, "lat", event.target.value)}
                      required
                    />
                  </div>
                  <div className="form-field">
                    <label>Longitude</label>
                    <input
                      type="number"
                      step="0.0001"
                      value={item.coordinates.lng}
                      onChange={(event) => updateItem(item.id, "lng", event.target.value)}
                      required
                    />
                  </div>
                  <div className="form-field">
                    <label>Property Type</label>
                    <select
                      value={item.property_type}
                      onChange={(event) => updateItem(item.id, "property_type", event.target.value)}
                    >
                      {PROPERTY_TYPES.map((type) => (
                        <option key={type} value={type}>
                          {type}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="form-field">
                    <label>Subtype</label>
                    <select
                      value={item.property_subtype}
                      onChange={(event) => updateItem(item.id, "property_subtype", event.target.value)}
                    >
                      {PROPERTY_SUBTYPES_BY_TYPE[item.property_type].map((subtype) => (
                        <option key={subtype} value={subtype}>
                          {subtype}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="form-field">
                    <label>Carpet Area</label>
                    <input
                      type="number"
                      value={item.carpet_area_sqft}
                      onChange={(event) => updateItem(item.id, "carpet_area_sqft", event.target.value)}
                      required
                    />
                  </div>
                  <div className="form-field">
                    <label>Age</label>
                    <input
                      type="number"
                      value={item.age_years}
                      onChange={(event) => updateItem(item.id, "age_years", event.target.value)}
                      required
                    />
                  </div>
                </div>
              </article>
            ))}
          </div>

          <div className="grid-form two-col">
            <div className="form-field">
              <label>Stress Scenario</label>
              <select value={stressScenario} onChange={(event) => setStressScenario(event.target.value)}>
                {STRESS_SCENARIOS.map((scenario) => (
                  <option key={scenario} value={scenario}>
                    {scenario}
                  </option>
                ))}
              </select>
            </div>
            <button type="submit" className="btn-primary" disabled={!canSubmit || submitLoading}>
              Submit batch job
            </button>
          </div>
        </form>

        {submitLoading && <LoadingState message="Queuing batch valuation..." />}
        <ErrorAlert error={submitError} title="Batch enqueue failed" />

        {batchResponse && (
          <div className="response-box">
            <h4>Queued</h4>
            <p>Batch ID: {batchResponse.batch_id}</p>
            <p>Status URL: {batchResponse.status_url}</p>
          </div>
        )}
      </GlassCard>

      <GlassCard title="Track Batch Status" subtitle="Polling starts when batch ID is set">
        <div className="grid-form two-col">
          <div className="form-field">
            <label htmlFor="tracking-id">Batch ID</label>
            <input
              id="tracking-id"
              value={trackingBatchId}
              onChange={(event) => setTrackingBatchId(event.target.value)}
              placeholder="Paste batch_id"
            />
          </div>
          <button
            type="button"
            className="btn-outline"
            onClick={() => batchStatusQuery.refetch()}
            disabled={!isTrackable}
          >
            Refresh now
          </button>
        </div>

        {batchStatusQuery.isLoading && <LoadingState message="Checking batch progress..." />}
        <ErrorAlert error={batchStatusQuery.error} title="Status lookup failed" />

        {batchStatusQuery.data && (
          <div className="response-box">
            <div className="toolbar-row">
              <h4>Current State</h4>
              <StatusBadge label={batchStatusQuery.data.state} variant="INFO" />
            </div>
            <p>Requested: {batchStatusQuery.data.requested_count}</p>
            <p>Processed: {batchStatusQuery.data.processed_count}</p>
            <p>Failed: {batchStatusQuery.data.failed_count}</p>
            <p>Progress: {batchStatusQuery.data.progress_pct}%</p>
          </div>
        )}
      </GlassCard>
    </div>
  );
}
