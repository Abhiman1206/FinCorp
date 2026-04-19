import { useEffect, useMemo, useState } from "react";
import { useFieldArray, useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";

import ErrorAlert from "../components/ErrorAlert";
import GlassCard from "../components/GlassCard";
import LoadingState from "../components/LoadingState";
import ValuationResultPanel from "../components/ValuationResultPanel";
import { useAuth } from "../context/AuthContext";
import {
  LEGAL_STATUS,
  OCCUPANCY_STATUS,
  PROPERTY_SUBTYPES_BY_TYPE,
  PROPERTY_TYPES,
  TENURE_TYPES,
  submitValuation,
} from "../services/fincorpApi";
import { toTitleFromSnake } from "../utils/format";

const optionalString = z.preprocess((value) => {
  if (typeof value !== "string") {
    return value;
  }
  const trimmed = value.trim();
  return trimmed.length === 0 ? undefined : trimmed;
}, z.string().optional());

const optionalNumber = z.preprocess((value) => {
  if (value === "" || value === null || value === undefined) {
    return undefined;
  }
  const numeric = Number(value);
  return Number.isNaN(numeric) ? undefined : numeric;
}, z.number().optional());

const valuationSchema = z
  .object({
    address: optionalString,
    lat: optionalNumber,
    lng: optionalNumber,
    property_type: z.enum(PROPERTY_TYPES),
    property_subtype: z.string().min(1),
    carpet_area_sqft: z.coerce.number().gt(0),
    age_years: z.coerce.number().int().gte(0),
    floor_number: optionalNumber,
    total_floors: optionalNumber,
    has_lift: z.boolean().optional(),
    occupancy_status: optionalString,
    monthly_rent_inr: optionalNumber,
    tenure_type: optionalString,
    lease_years_remaining: optionalNumber,
    legal_status_indicator: optionalString,
    legal_context_text: optionalString,
    rera_registered: z.boolean().optional(),
    built_up_area_sqft: optionalNumber,
    caller_reference_id: optionalString,
    images: z
      .array(
        z.object({
          url: optionalString,
          source_trust: z.enum(["HIGH", "MEDIUM", "LOW"]).default("MEDIUM"),
        }),
      )
      .max(10),
  })
  .refine(
    (value) => {
      const hasCoordinates = value.lat !== undefined && value.lng !== undefined;
      return Boolean(value.address) || hasCoordinates;
    },
    {
      message: "Provide either address or both latitude and longitude.",
      path: ["address"],
    },
  );

function cleanPayload(value) {
  if (Array.isArray(value)) {
    return value
      .map((item) => cleanPayload(item))
      .filter((item) => item !== undefined && item !== null);
  }

  if (value && typeof value === "object") {
    const output = {};
    for (const [key, nested] of Object.entries(value)) {
      const cleaned = cleanPayload(nested);
      if (
        cleaned !== undefined &&
        cleaned !== null &&
        !(typeof cleaned === "string" && cleaned.trim() === "")
      ) {
        output[key] = cleaned;
      }
    }
    return output;
  }

  return value;
}

function toPayload(values) {
  const payload = {
    address: values.address,
    coordinates:
      values.lat !== undefined && values.lng !== undefined
        ? {
            lat: values.lat,
            lng: values.lng,
          }
        : undefined,
    property_type: values.property_type,
    property_subtype: values.property_subtype,
    carpet_area_sqft: values.carpet_area_sqft,
    age_years: values.age_years,
    floor_number: values.floor_number,
    total_floors: values.total_floors,
    has_lift: values.has_lift,
    occupancy_status: values.occupancy_status,
    monthly_rent_inr: values.monthly_rent_inr,
    tenure_type: values.tenure_type,
    lease_years_remaining: values.lease_years_remaining,
    legal_status_indicator: values.legal_status_indicator,
    legal_context_text: values.legal_context_text,
    rera_registered: values.rera_registered,
    built_up_area_sqft: values.built_up_area_sqft,
    caller_reference_id: values.caller_reference_id,
    images: values.images?.filter((item) => item.url),
  };

  return cleanPayload(payload);
}

export default function ValuatePage() {
  const { token } = useAuth();
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  const {
    register,
    handleSubmit,
    control,
    setValue,
    formState: { errors },
  } = useForm({
    resolver: zodResolver(valuationSchema),
    defaultValues: {
      address: "",
      lat: 18.5204,
      lng: 73.8567,
      property_type: "RESIDENTIAL",
      property_subtype: "APARTMENT",
      carpet_area_sqft: 850,
      age_years: 10,
      legal_status_indicator: "CLEAR",
      tenure_type: "FREEHOLD",
      occupancy_status: "SELF_OCCUPIED",
      images: [],
    },
  });

  const { fields, append, remove } = useFieldArray({
    control,
    name: "images",
  });

  const propertyType = useWatch({ control, name: "property_type" });
  const propertySubtype = useWatch({ control, name: "property_subtype" });
  const subtypeOptions = useMemo(
    () => PROPERTY_SUBTYPES_BY_TYPE[propertyType] || [],
    [propertyType],
  );

  useEffect(() => {
    if (!subtypeOptions.length) {
      return;
    }

    if (!subtypeOptions.includes(propertySubtype)) {
      setValue("property_subtype", subtypeOptions[0], { shouldValidate: true });
    }
  }, [propertySubtype, setValue, subtypeOptions]);

  const onSubmit = async (values) => {
    setSubmitting(true);
    setError(null);

    try {
      const payload = toPayload(values);
      const response = await submitValuation(payload, token);
      setResult(response);
    } catch (err) {
      setResult(null);
      setError(err);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="page-stack">
      <GlassCard title="Collateral Valuation" subtitle="Single property valuation with full contract support">
        <form onSubmit={handleSubmit(onSubmit)} className="grid-form three-col">
          <div className="form-field span-3">
            <label htmlFor="address">Address (optional if coordinates provided)</label>
            <input id="address" placeholder="Street, city, state" {...register("address")} />
            {errors.address && <p className="field-error">{errors.address.message}</p>}
          </div>

          <div className="form-field">
            <label htmlFor="lat">Latitude</label>
            <input id="lat" type="number" step="0.0001" {...register("lat")} />
          </div>
          <div className="form-field">
            <label htmlFor="lng">Longitude</label>
            <input id="lng" type="number" step="0.0001" {...register("lng")} />
          </div>
          <div className="form-field">
            <label htmlFor="property_type">Property Type</label>
            <select id="property_type" {...register("property_type")}>
              {PROPERTY_TYPES.map((type) => (
                <option key={type} value={type}>
                  {toTitleFromSnake(type)}
                </option>
              ))}
            </select>
          </div>

          <div className="form-field">
            <label htmlFor="property_subtype">Subtype</label>
            <select id="property_subtype" {...register("property_subtype")}>
              {subtypeOptions.map((subtype) => (
                <option key={subtype} value={subtype}>
                  {toTitleFromSnake(subtype)}
                </option>
              ))}
            </select>
          </div>
          <div className="form-field">
            <label htmlFor="carpet_area_sqft">Carpet Area (sqft)</label>
            <input id="carpet_area_sqft" type="number" {...register("carpet_area_sqft")} />
          </div>
          <div className="form-field">
            <label htmlFor="age_years">Age (years)</label>
            <input id="age_years" type="number" {...register("age_years")} />
          </div>

          <div className="form-field">
            <label htmlFor="floor_number">Floor Number</label>
            <input id="floor_number" type="number" {...register("floor_number")} />
          </div>
          <div className="form-field">
            <label htmlFor="total_floors">Total Floors</label>
            <input id="total_floors" type="number" {...register("total_floors")} />
          </div>
          <div className="form-field checkbox-field">
            <label>
              <input type="checkbox" {...register("has_lift")} /> Has lift
            </label>
          </div>

          <div className="form-field">
            <label htmlFor="occupancy_status">Occupancy</label>
            <select id="occupancy_status" {...register("occupancy_status")}>
              <option value="">--</option>
              {OCCUPANCY_STATUS.map((status) => (
                <option key={status} value={status}>
                  {toTitleFromSnake(status)}
                </option>
              ))}
            </select>
          </div>
          <div className="form-field">
            <label htmlFor="monthly_rent_inr">Monthly Rent INR</label>
            <input id="monthly_rent_inr" type="number" {...register("monthly_rent_inr")} />
          </div>
          <div className="form-field">
            <label htmlFor="built_up_area_sqft">Built-up Area (sqft)</label>
            <input id="built_up_area_sqft" type="number" {...register("built_up_area_sqft")} />
          </div>

          <div className="form-field">
            <label htmlFor="tenure_type">Tenure</label>
            <select id="tenure_type" {...register("tenure_type")}>
              <option value="">--</option>
              {TENURE_TYPES.map((tenure) => (
                <option key={tenure} value={tenure}>
                  {toTitleFromSnake(tenure)}
                </option>
              ))}
            </select>
          </div>
          <div className="form-field">
            <label htmlFor="lease_years_remaining">Lease Years Remaining</label>
            <input id="lease_years_remaining" type="number" {...register("lease_years_remaining")} />
          </div>
          <div className="form-field">
            <label htmlFor="legal_status_indicator">Legal Status</label>
            <select id="legal_status_indicator" {...register("legal_status_indicator")}>
              <option value="">--</option>
              {LEGAL_STATUS.map((status) => (
                <option key={status} value={status}>
                  {toTitleFromSnake(status)}
                </option>
              ))}
            </select>
          </div>

          <div className="form-field span-2">
            <label htmlFor="legal_context_text">Legal Context</label>
            <textarea id="legal_context_text" rows={3} {...register("legal_context_text")} />
          </div>
          <div className="form-field checkbox-field">
            <label>
              <input type="checkbox" {...register("rera_registered")} /> RERA registered
            </label>
          </div>

          <div className="form-field span-3">
            <label htmlFor="caller_reference_id">Caller Reference ID</label>
            <input id="caller_reference_id" {...register("caller_reference_id")} />
          </div>

          <div className="form-field span-3">
            <div className="toolbar-row">
              <label>Property Images (URL + trust)</label>
              <button
                type="button"
                className="btn-outline"
                onClick={() => append({ url: "", source_trust: "MEDIUM" })}
                disabled={fields.length >= 10}
              >
                Add image
              </button>
            </div>

            {fields.length === 0 && <p className="muted">No images added.</p>}

            <div className="image-list">
              {fields.map((field, index) => (
                <div className="grid-form three-col" key={field.id}>
                  <div className="form-field span-2">
                    <input
                      placeholder="https://example.com/image.jpg"
                      {...register(`images.${index}.url`)}
                    />
                  </div>
                  <div className="form-field">
                    <select {...register(`images.${index}.source_trust`)}>
                      <option value="HIGH">HIGH</option>
                      <option value="MEDIUM">MEDIUM</option>
                      <option value="LOW">LOW</option>
                    </select>
                  </div>
                  <button type="button" className="btn-text" onClick={() => remove(index)}>
                    Remove image
                  </button>
                </div>
              ))}
            </div>
          </div>

          <button type="submit" className="btn-primary span-3" disabled={submitting}>
            Generate valuation
          </button>
        </form>

        {submitting && <LoadingState message="Running ingestion, analysis, prediction, and reporting..." />}
        <ErrorAlert error={error} title="Valuation failed" />
      </GlassCard>

      {result && <ValuationResultPanel result={result} />}
    </div>
  );
}
