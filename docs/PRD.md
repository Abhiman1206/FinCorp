# Product Requirements Document (PRD)
## AI-Powered Collateral Valuation & Resale Liquidity Engine — MVP

**Version:** 1.0  
**Status:** Draft  
**Document Owner:** Product Team  
**Last Updated:** April 2026  

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Problem Statement](#2-problem-statement)
3. [Goals & Success Metrics](#3-goals--success-metrics)
4. [Scope: MVP vs. Future Phases](#4-scope-mvp-vs-future-phases)
5. [System Architecture Overview](#5-system-architecture-overview)
6. [Functional Requirements](#6-functional-requirements)
7. [Data Inputs & Feature Engineering](#7-data-inputs--feature-engineering)
8. [Valuation & Liquidity Models](#8-valuation--liquidity-models)
9. [Output Specification](#9-output-specification)
10. [API Contract](#10-api-contract)
11. [Non-Functional Requirements](#11-non-functional-requirements)
12. [Fraud & Risk Safeguards](#12-fraud--risk-safeguards)
13. [Explainability & Governance](#13-explainability--governance)
14. [Tech Stack Recommendations](#14-tech-stack-recommendations)
15. [Evaluation Criteria & Acceptance Tests](#15-evaluation-criteria--acceptance-tests)
16. [Open Questions & Assumptions](#16-open-questions--assumptions)

---

## 1. Executive Summary

This document defines the product requirements for building the **MVP** of an AI-Powered Collateral Valuation and Resale Liquidity Engine. The system is designed for Non-Banking Financial Companies (NBFCs) and secured lenders that underwrite property-backed loans (Loan Against Property / LAP).

The core value proposition is simple: replace subjective, point-in-time property appraisals with a **continuous, data-driven intelligence layer** that answers both questions a lender needs answered simultaneously:

- **What is this asset worth today?**
- **How quickly and reliably can it be liquidated if the borrower defaults?**

The MVP will expose a REST API that accepts a structured property input payload and returns a multi-dimensional collateral risk report covering estimated market value, distress sale value, resale potential index, estimated time to liquidate, a confidence score, and explainable risk flags. This output integrates directly into the lender's loan origination system (LOS).

---

## 2. Problem Statement

### 2.1 Current State Pain Points

For NBFCs and secured lenders, property-backed lending depends on two fundamental and historically siloed assessments. These are answered by different teams, using different methods, at different stages of the credit process.

**Valuation Pain Points:**

Traditional appraisal methods rely on manual site inspections, subjective broker opinions, and statutory circle rates. Circle rates, set by state governments for stamp duty purposes, are chronically delayed and frequently fail to capture real-time micro-market dynamics. This introduces significant variance, cognitive bias, and inconsistency into the underwriting process.

**Liquidity Pain Points:**

Standard appraisal methodology treats valuation as a static snapshot while entirely ignoring the temporal realities of asset disposition. In a default scenario, the institution's ultimate recourse is the seizure and liquidation of the collateral. An asset's intrinsic value is functionally irrelevant if it cannot be liquidated within an acceptable timeframe.

**The Resulting Business Impact:**

- Large valuation variance leads to systemic mispricing of credit risk
- Overly conservative LTV limits penalize creditworthy borrowers and suppress credit expansion
- Absence of liquidity modeling means lenders cannot accurately project holding costs, deterioration risk, and capital impairment during a recovery scenario
- Slow, manual credit decisioning increases turnaround times and operational cost

### 2.2 Core Problem Statement

Design a **data-led valuation and liquidity engine** that can consistently and transparently estimate both the **asset value** and the **resale risk** of a property collateral, producing structured, range-based outputs suitable for automated integration into loan underwriting workflows.

---

## 3. Goals & Success Metrics

### 3.1 MVP Goals

| Goal | Description |
|---|---|
| Automated Valuation | Produce a defensible market value range for a given property input without requiring a manual site visit |
| Liquidity Quantification | Estimate time-to-liquidate and resale potential as structured, probabilistic outputs |
| Distress Pricing | Calculate a realistic distress/forced-sale value using a dynamic, risk-adjusted liquidity discount |
| Explainability | Surface the top drivers and risk flags behind every output in human-readable form |
| API-First Delivery | Expose all outputs via a documented REST API for LOS integration |

### 3.2 Key Performance Indicators (KPIs)

| Metric | MVP Target |
|---|---|
| Valuation MAPE (Mean Absolute Percentage Error) | ≤ 15% vs. verified transaction benchmarks |
| Confidence Score calibration | Stated confidence of 0.80 should correspond to ~80% empirical accuracy |
| API Response Time (p95) | ≤ 3 seconds for standard residential inputs |
| Input Completeness Coverage | System returns a valid output for ≥ 90% of submitted mandatory-field payloads |
| Risk Flag Precision | ≥ 70% of generated risk flags confirmed as valid by credit underwriters in sampling |
| RPI vs. Actual Days-on-Market Correlation | Spearman's ρ ≥ 0.60 on backtested listings |

---

## 4. Scope: MVP vs. Future Phases

### 4.1 MVP Scope (In Scope)

- Residential property valuation: apartments (BHK configurations), villas, and independent houses
- Indian market: Tier 1 and Tier 2 cities, using public circle rate data and open listing proxies
- Rule-based and lightweight ML models for market value estimation
- Heuristic + scoring model for Resale Potential Index (RPI)
- Static liquidity discount tables with dynamic adjustment factors
- Time-to-liquidate estimation as a computed range
- REST API with JSON input/output
- SHAP-based feature contribution output (top 5 drivers and top 3 risk flags)
- Fraud sanity checks on inputs (size, location, type plausibility)

### 4.2 Out of Scope for MVP (Future Phases)

| Feature | Phase |
|---|---|
| Computer vision / image-based condition scoring | Phase 2 |
| NLP parsing of title documents and legal encumbrance certificates | Phase 2 |
| Commercial and industrial property types | Phase 2 |
| Full survival analysis (DeepHit / Random Survival Forests) for time-to-liquidate | Phase 2 |
| Real-time transaction feed APIs (Propstack, SRO data) | Phase 2 |
| Geographic Weighted Regression for spatial modeling | Phase 3 |
| Leasehold vs. freehold automated detection from registry APIs | Phase 3 |

---

## 5. System Architecture Overview

The MVP is designed as a **stateless, synchronous REST API service** backed by a model inference layer. The architecture separates concerns across four distinct stages.

```
[Caller: LOS / Underwriting System]
          |
          | HTTP POST /v1/valuate
          |
[Input Validation & Preprocessing Layer]
  - Mandatory field checks
  - Geocoding (address → lat/long)
  - Sanity flag generation
          |
[Feature Engineering Layer]
  - Circle rate lookup (static table / DB)
  - Infrastructure Proximity Index calculation (PostGIS / Haversine)
  - Neighbourhood Quality Score derivation
  - Property attribute normalization
  - Market Activity Proxy derivation (listing density from cached data)
          |
[Model Inference Layer]
  - Market Value AVM (XGBoost / CatBoost ensemble)
  - Quantile Regression → Value Range + Confidence Score
  - RPI Weighted Composite Scorer
  - Liquidity Discount Calculator
  - Time-to-Liquidate Estimator
          |
[Explainability & Output Assembly Layer]
  - SHAP value computation
  - Driver / Risk Flag narrative generation
  - JSON response assembly
          |
[JSON Response → Caller]
```

### 5.1 Data Dependencies for MVP

| Data Source | Type | Usage | Availability |
|---|---|---|---|
| State Government Circle Rate tables | Static DB | Statutory floor value; mandatory pricing anchor | Public; periodic manual update |
| Open real estate listing aggregators (99acres, MagicBricks scrape snapshots) | Cached batch | Market activity proxies, listing density | Weekly batch refresh |
| OpenStreetMap / Google Maps API | API call per request | Infrastructure Proximity Index (distance calculations) | Paid API; low latency |
| Synthetic training dataset | Internal | AVM model training for MVP | Team-constructed; validated against public benchmarks |
| RERA project registry | Static DB | Compliance flags, project approval status | Public portals |

---

## 6. Functional Requirements

### 6.1 Input Handling

| Req ID | Requirement | Priority |
|---|---|---|
| FR-01 | System must accept a structured JSON payload via POST request | P0 |
| FR-02 | System must validate all mandatory fields and return a 400 error with field-level messages for missing or malformed inputs | P0 |
| FR-03 | System must accept either a full address string OR lat/long coordinates; if address is provided, system must geocode it internally | P0 |
| FR-04 | System must accept optional fields (occupancy, legal status indicators, images) without failing if absent | P0 |
| FR-05 | System must log all input payloads (with PII masking) for model retraining and audit purposes | P1 |

### 6.2 Valuation Engine

| Req ID | Requirement | Priority |
|---|---|---|
| FR-06 | System must compute an Estimated Market Value as a range (lower bound, median estimate, upper bound) in INR | P0 |
| FR-07 | Market Value estimation must incorporate circle rate as a mandatory floor constraint; the lower bound of the output range must never fall below the applicable circle rate | P0 |
| FR-08 | System must apply property-type-specific depreciation functions based on age vintage (new < 5 yr, mid 5–15 yr, old > 15 yr) | P0 |
| FR-09 | System must generate a Confidence Score between 0 and 1, where the score reflects the width of the prediction interval relative to the median estimate | P0 |
| FR-10 | Confidence Score below 0.50 must automatically set a `requires_manual_review: true` flag in the response | P0 |

### 6.3 Liquidity Engine

| Req ID | Requirement | Priority |
|---|---|---|
| FR-11 | System must compute a Resale Potential Index (RPI) as a continuous score from 0 to 100 using a weighted composite of location, asset fungibility, market dynamics, physical condition proxy, and legal clarity signals | P0 |
| FR-12 | System must derive an Estimated Time to Liquidate as a days range (e.g., 45–90 days) derived from the RPI and market activity proxies | P0 |
| FR-13 | System must compute a Distress Sale Value range using the formula: `Distress Value = Market Value × (1 − Liquidity Discount)` where the discount is dynamically determined by asset type, RPI, and market depth | P0 |
| FR-14 | Distress Sale Value lower bound must be used as the effective collateral floor for LTV calculation purposes, and this relationship must be stated in the API documentation | P1 |

### 6.4 Explainability & Risk Flags

| Req ID | Requirement | Priority |
|---|---|---|
| FR-15 | System must return the top 5 value drivers with their directional contribution (positive or negative) and an approximate INR impact | P0 |
| FR-16 | System must return up to 5 structured risk flags from a pre-defined taxonomy | P0 |
| FR-17 | Each risk flag must include a severity level (LOW, MEDIUM, HIGH, CRITICAL) | P1 |
| FR-18 | System must return a plain-language summary string (≤ 3 sentences) synthesizing the overall collateral assessment | P1 |

---

## 7. Data Inputs & Feature Engineering

### 7.1 Input Schema

**Mandatory Inputs:**

| Field | Type | Description |
|---|---|---|
| `address` OR `coordinates` | String OR `{lat, lng}` | Property location. Address will be geocoded internally. |
| `property_type` | Enum | `RESIDENTIAL`, `COMMERCIAL`, `INDUSTRIAL` |
| `property_subtype` | Enum | `APARTMENT`, `VILLA`, `INDEPENDENT_HOUSE`, `PLOT`, `SHOP`, `WAREHOUSE` |
| `carpet_area_sqft` | Float | Carpet area of the property in square feet |
| `age_years` | Integer | Age of the construction in years |

**Optional Inputs (MVP):**

| Field | Type | Description | Impact |
|---|---|---|---|
| `floor_number` | Integer | Floor level within the building | Floor premium/discount |
| `total_floors` | Integer | Total floors in the building | Top-floor and penthouse adjustments |
| `has_lift` | Boolean | Presence of elevator access | Accessibility premium |
| `occupancy_status` | Enum | `SELF_OCCUPIED`, `RENTED`, `VACANT` | Rental yield proxy, investor demand signal |
| `monthly_rent_inr` | Float | Current or estimated monthly rent | Yield calculation |
| `legal_status_indicator` | Enum | `CLEAR`, `SUSPECTED_ENCUMBRANCE`, `DISPUTED` | Liquidity discount multiplier |
| `rera_registered` | Boolean | Whether the project is RERA registered | Compliance premium |
| `built_up_area_sqft` | Float | Built-up area; used for cross-validation against carpet area | Fraud detection |

### 7.2 Feature Engineering Pipeline

**Feature 1: Circle Rate Benchmark**

The applicable circle rate is retrieved from a pre-loaded, state-wise circle rate database keyed on sub-registrar office jurisdiction. The system maps the property's geocoordinates to the nearest applicable SRO zone and retrieves the rate per sq ft for the given property type. This value anchors the statutory floor constraint.

**Feature 2: Infrastructure Proximity Index (IPI)**

The IPI quantifies the distance from the subject property to key urban amenities, calculated using the Haversine formula on lat/long coordinates against a pre-loaded Points of Interest (POI) database from OpenStreetMap.

| Amenity | Distance Bands | IPI Weight (MVP) |
|---|---|---|
| Metro / Rail Station | < 500m, 500m–1.5km, 1.5–3km, > 3km | 0.30 |
| Central Business District | < 3km, 3–8km, 8–15km, > 15km | 0.20 |
| Primary School | < 500m, 500m–1km, > 1km | 0.10 |
| Hospital (50+ beds) | < 1km, 1–3km, > 3km | 0.10 |
| Highway / Arterial Road | < 200m (negative), 200m–1km (positive), > 1km | 0.15 |
| Commercial Hub | < 1km, 1–3km, > 3km | 0.15 |

Note: Highway adjacency below 200m applies a negative externality penalty due to noise and pollution. This non-linearity is handled via a lookup table in the MVP rather than Geographic Weighted Regression (reserved for Phase 3).

**Feature 3: Neighbourhood Quality Score**

Derived from the surrounding land use classification within a 500m radius of the property, using OSM polygon data. Scoring categories and their weights are as follows:

- Planned residential zone with parks and amenities: +15 pts
- Mixed-use (residential + commercial): +8 pts
- Predominantly commercial: +5 pts
- Unplanned / informal settlement zones within 200m: −15 pts
- Industrial land use within 500m: −20 pts

**Feature 4: Property Attribute Features**

Standard hedonic property features are normalized and encoded:

- `age_bracket`: Categorical encoding — NEW (0–5 yrs), MID (5–15 yrs), OLD (> 15 yrs)
- `area_per_room_ratio`: Carpet area divided by BHK count (for residential)
- `floor_ratio`: Floor number divided by total floors (penthouse premium if ratio ≥ 0.85)
- `configuration_fungibility_score`: Standard 1BHK/2BHK/3BHK configurations score 1.0; irregular or very large layouts score 0.5–0.7; plots and commercial properties are handled via separate sub-models

**Feature 5: Market Activity Proxies**

Derived from a weekly-refreshed snapshot of listings data cached from public real estate portals:

- `listing_density_score`: Number of active listings within a 1km radius, normalized by locality average
- `price_to_asking_ratio`: Ratio of recent transaction prices to active listing prices in the micro-market, where available. Values below 0.90 indicate a buyer's market.
- `absorption_proxy`: Rate of listings moving from "active" to "sold/removed" within 90 days. High absorption (> 60%) signals strong demand.

### 7.3 Legal & Ownership Signals (MVP Simplified)

For the MVP, full NLP-based title document parsing is deferred to Phase 2. Legal signals are captured via the optional `legal_status_indicator` input field, supplemented by automated checks:

- If `legal_status_indicator = DISPUTED`, the Liquidity Discount is multiplied by a factor of 1.5x and a CRITICAL risk flag is generated
- If `rera_registered = false` for apartments in metros, a HIGH risk flag for regulatory non-compliance is generated
- CERSAI charge lookup is a Phase 2 feature; in the MVP, a disclaimer flag is emitted noting that third-party encumbrances were not verified

---

## 8. Valuation & Liquidity Models

### 8.1 Market Value AVM

**MVP Model: Gradient Boosting Ensemble**

The primary valuation model for the MVP is an XGBoost or CatBoost regressor trained on a synthetic dataset constructed from public circle rate benchmarks, representative listing price data, and published research on Indian residential property valuation.

**Input Feature Vector:**

```
[circle_rate_psf, ipi_score, neighbourhood_quality_score, carpet_area_sqft,
 age_bracket_encoded, floor_ratio, configuration_fungibility_score,
 listing_density_score, absorption_proxy, price_to_asking_ratio,
 property_type_encoded, city_tier_encoded]
```

**Output:** Point estimate of market value per sq ft, converted to total value using carpet area.

**Quantile Regression for Value Range:**

To produce a range rather than a point estimate, the model is trained with quantile loss functions at the 10th, 50th, and 90th percentiles. These three outputs form the `lower_bound`, `median_estimate`, and `upper_bound` of the `market_value_range` in the API response.

**Confidence Score Derivation:**

```
confidence_score = 1 − (upper_bound − lower_bound) / median_estimate
```

A tight spread (< 10% of median) yields a score approaching 1.0. A wide spread (> 40% of median, common for highly unique or data-sparse properties) yields a score below 0.60.

**Sanity Constraints:**

- `lower_bound` ≥ circle_rate × carpet_area_sqft (mandatory floor)
- `upper_bound` ≤ lower_bound × 2.5 (hard cap on range width to prevent unrealistic outputs)

### 8.2 Resale Potential Index (RPI)

The RPI is a weighted composite score calculated deterministically from the engineered features. It does not use a trained ML model in the MVP, enabling full transparency and auditability.

**Composite Formula:**

```
RPI = (w1 × Location_Score) + (w2 × Fungibility_Score) + 
      (w3 × Market_Absorption_Score) + (w4 × Condition_Score) + 
      (w5 × Legal_Clarity_Score)
```

**Pillar Definitions and MVP Weights:**

| Pillar | Score Source | MVP Weight |
|---|---|---|
| Location & Accessibility | Normalized IPI + Neighbourhood Quality Score | 35% |
| Asset Fungibility | Configuration fungibility score + subtype normality | 25% |
| Market Absorption Dynamics | Absorption proxy + listing density score | 20% |
| Physical Condition & Age | Inverted age bracket score + floor accessibility bonus | 10% |
| Legal & Regulatory Clarity | Legal status indicator + RERA status | 10% |

Each pillar is scored 0–100 and the weighted average yields the final RPI on a 0–100 scale.

**RPI Interpretation and Routing:**

| RPI Range | Classification | Underwriting Action |
|---|---|---|
| 80 – 100 | Highly Liquid / Prime Collateral | Straight-through processing eligible; aggressive LTV permissible |
| 50 – 79 | Moderate Liquidity | Standard underwriting review required |
| < 50 | Illiquid / High-Risk Collateral | Mandatory senior underwriter review; restrictive LTV caps; possible rejection |

### 8.3 Liquidity Discount & Distress Sale Value

**Dynamic Liquidity Discount Calculation:**

The liquidity discount is not a fixed percentage. It is derived from a lookup table cross-referenced with dynamic adjustment factors.

**Base Discount by Asset Type (MVP):**

| Asset Type | Base Liquidity Discount |
|---|---|
| Standard 2BHK / 3BHK Apartment, Metro | 12–18% |
| Villa / Independent House | 18–25% |
| Residential Plot | 20–28% |
| Commercial Shop / Office | 22–30% |
| Warehouse / Industrial | 28–40% |

**Adjustment Factors Applied to Base Discount:**

| Factor | Condition | Adjustment |
|---|---|---|
| RPI | RPI < 50 | +8% to discount |
| RPI | RPI > 80 | −5% to discount |
| Legal Status | DISPUTED | +15% to discount |
| Market Absorption | Absorption proxy < 30% | +5% to discount |
| Age | OLD (> 15 yrs) | +4% to discount |
| City Tier | Tier 1 city | −3% to discount |

**Distress Sale Value Calculation:**

```
distress_value_lower = market_value_lower × (1 − max_adjusted_discount)
distress_value_upper = market_value_upper × (1 − min_adjusted_discount)
```

### 8.4 Time-to-Liquidate Estimation

For the MVP, Time-to-Liquidate (TTL) is derived from the RPI and market activity proxies using a calibrated lookup table, rather than a full survival analysis model (deferred to Phase 2).

| RPI Band | Base TTL Range (Days) |
|---|---|
| 80–100 | 20 – 45 days |
| 65–79 | 45 – 75 days |
| 50–64 | 75 – 120 days |
| 35–49 | 120 – 180 days |
| < 35 | 180+ days (flagged as highly illiquid) |

**TTL Adjustment Rules:**

- If `absorption_proxy < 30%`: TTL upper bound is extended by 30%
- If `legal_status_indicator = DISPUTED`: TTL lower bound is doubled
- If `property_subtype = PLOT` in a non-metro: TTL range is widened by 20 additional days on each bound

---

## 9. Output Specification

### 9.1 API Response Schema

All outputs are returned as a JSON object. The canonical structure is:

```json
{
  "request_id": "uuid-v4",
  "timestamp": "ISO-8601",
  "status": "SUCCESS",
  
  "market_value_range": {
    "lower_bound_inr": 9500000,
    "median_estimate_inr": 10500000,
    "upper_bound_inr": 11500000,
    "currency": "INR"
  },

  "distress_value_range": {
    "lower_bound_inr": 7500000,
    "upper_bound_inr": 9000000,
    "liquidity_discount_applied_pct": 18.5,
    "currency": "INR"
  },

  "resale_potential_index": 72,
  "rpi_classification": "MODERATE_LIQUIDITY",

  "estimated_time_to_liquidate_days": {
    "lower_bound": 45,
    "upper_bound": 90
  },

  "confidence_score": 0.68,
  "requires_manual_review": false,

  "key_value_drivers": [
    {
      "driver": "proximity_to_metro_station",
      "direction": "POSITIVE",
      "approximate_inr_impact": 800000,
      "description": "Property is within 600m of a metro station, commanding a significant location premium."
    },
    {
      "driver": "standard_2bhk_configuration",
      "direction": "POSITIVE",
      "approximate_inr_impact": 300000,
      "description": "Standard 2BHK configuration ensures high buyer demand and asset fungibility."
    },
    {
      "driver": "mid_age_construction",
      "direction": "NEGATIVE",
      "approximate_inr_impact": -400000,
      "description": "Property age of 11 years applies a standard depreciation adjustment."
    }
  ],

  "risk_flags": [
    {
      "flag_code": "HIGH_MICRO_MARKET_COMPETITION",
      "severity": "MEDIUM",
      "description": "High listing density in the 1km radius indicates elevated competition, potentially extending time-to-sell."
    },
    {
      "flag_code": "RERA_REGISTRATION_UNVERIFIED",
      "severity": "LOW",
      "description": "RERA registration status was not provided. Lender should verify prior to disbursement."
    }
  ],

  "collateral_summary": "This 2BHK apartment in a well-connected location presents moderate collateral quality. Strong infrastructure proximity supports the valuation, though high micro-market competition moderately extends the expected liquidation window. Standard underwriting review is recommended.",

  "model_metadata": {
    "avm_model_version": "1.0.0",
    "rpi_model_version": "1.0.0",
    "data_snapshot_date": "2026-04-14",
    "circle_rate_reference": "DLC Rate, Pune Urban, April 2026"
  }
}
```

### 9.2 Risk Flag Taxonomy (MVP)

The following is the pre-defined set of risk flags the MVP system can emit.

| Flag Code | Severity | Trigger Condition |
|---|---|---|
| `SIZE_ABOVE_LOCALITY_NORM` | HIGH | Declared carpet area > 2σ above locality average for subtype |
| `SIZE_BELOW_LOCALITY_NORM` | MEDIUM | Declared carpet area < locality minimum threshold for subtype |
| `LOCATION_PROPERTY_TYPE_MISMATCH` | HIGH | Industrial subtype geocodes to a prime residential zone, or vice versa |
| `DISPUTED_LEGAL_STATUS` | CRITICAL | `legal_status_indicator = DISPUTED` |
| `RERA_REGISTRATION_UNVERIFIED` | LOW | `rera_registered` field absent for apartment subtype |
| `HIGH_MICRO_MARKET_COMPETITION` | MEDIUM | Listing density score in top quartile for city |
| `LOW_MARKET_ABSORPTION` | HIGH | Absorption proxy < 30% |
| `HIGH_AGE_DEPRECIATION_RISK` | MEDIUM | Property age > 20 years |
| `SPARSE_COMPARABLE_DATA` | MEDIUM | Fewer than 5 comparable transactions found in 1km radius in past 6 months |
| `CONFIDENCE_BELOW_THRESHOLD` | HIGH | `confidence_score < 0.50` |
| `FLOOR_ACCESSIBILITY_CONCERN` | LOW | Floor > 4 and `has_lift = false` |

---

## 10. API Contract

### 10.1 Endpoint

```
POST /v1/collateral/valuate
Content-Type: application/json
Authorization: Bearer {api_key}
```

### 10.2 Request Body Schema

```json
{
  "address": "string (required if coordinates not provided)",
  "coordinates": {
    "lat": "float (required if address not provided)",
    "lng": "float (required if address not provided)"
  },
  "property_type": "RESIDENTIAL | COMMERCIAL | INDUSTRIAL",
  "property_subtype": "APARTMENT | VILLA | INDEPENDENT_HOUSE | PLOT | SHOP | WAREHOUSE",
  "carpet_area_sqft": "float",
  "age_years": "integer",
  "floor_number": "integer (optional)",
  "total_floors": "integer (optional)",
  "has_lift": "boolean (optional)",
  "occupancy_status": "SELF_OCCUPIED | RENTED | VACANT (optional)",
  "monthly_rent_inr": "float (optional)",
  "legal_status_indicator": "CLEAR | SUSPECTED_ENCUMBRANCE | DISPUTED (optional)",
  "rera_registered": "boolean (optional)",
  "built_up_area_sqft": "float (optional)",
  "caller_reference_id": "string (optional, lender's internal loan ID for correlation)"
}
```

### 10.3 Error Codes

| HTTP Status | Error Code | Description |
|---|---|---|
| 400 | `MISSING_MANDATORY_FIELD` | A required input field is absent |
| 400 | `INVALID_FIELD_VALUE` | An input field contains a value outside its valid range or enum set |
| 400 | `GEOCODING_FAILED` | The provided address could not be resolved to coordinates |
| 422 | `UNSUPPORTED_PROPERTY_TYPE` | The property type/subtype combination is not supported in MVP (e.g., Industrial) |
| 422 | `LOCATION_OUTSIDE_COVERAGE` | The property coordinates fall outside the MVP's supported city coverage |
| 500 | `MODEL_INFERENCE_ERROR` | Internal error during model execution |
| 503 | `SERVICE_UNAVAILABLE` | System under maintenance or data source unavailable |

Implementation note for MVP runtime:
- The live service currently emits `DEPENDENCY_OUTAGE` for the 503 dependency-unavailable path. For release gating, treat `SERVICE_UNAVAILABLE` and `DEPENDENCY_OUTAGE` as equivalent 503-class service availability failures unless/until contract unification is finalized.

---

## 11. Non-Functional Requirements

### 11.1 Performance

| Requirement | Target |
|---|---|
| API latency (p50) | ≤ 1.5 seconds |
| API latency (p95) | ≤ 3.0 seconds |
| API latency (p99) | ≤ 5.0 seconds |
| Throughput | ≥ 50 concurrent requests |
| Uptime SLA | 99.5% monthly |

### 11.2 Security

- All API access must be authenticated via API keys with per-key rate limiting
- All data in transit must be encrypted via TLS 1.2+
- PII fields (address, coordinates) must be masked in application logs
- Input payloads must not be stored longer than 90 days unless opted-in by the lender for model retraining

### 11.3 Auditability

- Every API response must include a `request_id` traceable to the internal model execution log
- The `model_metadata` block in every response must record the model version, data snapshot date, and circle rate reference used, to support audit and dispute resolution
- The system must support a `GET /v1/collateral/valuate/{request_id}` endpoint to retrieve the full response for any previously made request within a 90-day retention window

### 11.4 Fairness & Bias

- Explicit demographic identifiers must never be included in any model's feature space
- The model must be evaluated quarterly for disparate impact across city tiers and property types
- Infrastructure Proximity Index and verifiable physical attributes are intentionally weighted heavily to anchor valuations in objective, measurable utility rather than historically biased neighbourhood price anchors

---

## 12. Fraud & Risk Safeguards

The following automated sanity checks are executed during the Input Validation stage, prior to model inference.

### 12.1 Size Plausibility Check

The system maintains a pre-computed table of `{city, subtype, floor_type} → {min_sqft, median_sqft, max_sqft}` derived from public listings data.

- If `carpet_area_sqft < min_sqft × 0.7` for the subtype: emit `SIZE_BELOW_LOCALITY_NORM` flag
- If `carpet_area_sqft > median_sqft × 3.0` for the subtype: emit `SIZE_ABOVE_LOCALITY_NORM` flag and set `confidence_score × 0.8` penalty

### 12.2 Built-Up to Carpet Area Ratio Check

If both `built_up_area_sqft` and `carpet_area_sqft` are provided:

- The ratio `built_up_area / carpet_area` must fall between 1.10 and 1.60 for apartments (standard FSI norms in India)
- Ratios outside this band emit a `CONFIGURATION_ANOMALY` risk flag at HIGH severity

### 12.3 Location–Property Type Mismatch Check

Using the property's geocoordinates and the OSM land use layer:

- If `property_type = RESIDENTIAL` but the geocoordinates resolve to an industrial or agricultural OSM zone: emit `LOCATION_PROPERTY_TYPE_MISMATCH` at HIGH severity
- If `property_type = COMMERCIAL` but the geocoordinates resolve to a purely residential zone with no commercial zoning: emit `LOCATION_PROPERTY_TYPE_MISMATCH` at MEDIUM severity

### 12.4 Circle Rate Consistency Check

If the declared property details (type, size, location) imply a total value significantly below 2× the circle rate, the system treats this as a potential undervaluation input and emits a `BELOW_MARKET_DECLARATION_RISK` flag, prompting human review.

---

## 13. Explainability & Governance

### 13.1 SHAP-Based Feature Attribution

For each inference, the system computes SHAP (SHapley Additive exPlanations) values for the AVM model output. The top 5 features by absolute SHAP magnitude are returned in the `key_value_drivers` array, formatted with direction, approximate INR impact, and a human-readable description string.

**INR Impact Calculation:**

```
inr_impact = shap_value_psf × carpet_area_sqft
```

This produces an interpretable financial contribution: e.g., "Metro proximity contributed approximately ₹8,00,000 to the estimated value."

### 13.2 RPI Driver Transparency

Since the RPI is a deterministic weighted composite in the MVP, its full pillar-by-pillar breakdown is available on request via the `include_rpi_breakdown=true` query parameter, returning each pillar's raw score and weighted contribution.

### 13.3 Model Versioning and Change Control

- All model artifacts are versioned using semantic versioning (major.minor.patch)
- A model changelog must be maintained; any change that affects output by more than 5% on a benchmark validation set constitutes a minor version increment requiring sign-off from the Credit Risk team
- The `model_metadata.avm_model_version` field in every response creates an immutable audit link between every credit decision and the specific model that produced it

---

## 14. Tech Stack Recommendations

| Layer | Recommended Technology | Rationale |
|---|---|---|
| API Framework | FastAPI (Python) | High performance async support; native Pydantic input validation; automatic OpenAPI docs |
| AVM Model | XGBoost or CatBoost | Strong performance on tabular data; native quantile regression; SHAP-compatible |
| Feature Store / Circle Rate DB | PostgreSQL + PostGIS | Geospatial queries for IPI calculation; reliable for structured lookup tables |
| Geocoding | Google Maps Geocoding API or Nominatim (OSM) | Google for accuracy in Indian addresses; Nominatim as free fallback |
| POI / Land Use Data | OpenStreetMap via Overpass API (batch) + PostGIS | Free, comprehensive POI data for IPI calculation |
| SHAP Computation | shap Python library | Industry standard; compatible with XGBoost/CatBoost |
| Caching | Redis | Cache geocoding results and IPI computations for repeated property lookups |
| Containerization | Docker + Docker Compose | Environment consistency for MVP deployment |
| Logging | Structured JSON logs → ELK stack or CloudWatch | Supports audit trail and model monitoring |
| Testing | pytest + hypothesis | Unit tests for feature engineering; property-based testing for edge cases |

---

## 15. Evaluation Criteria & Acceptance Tests

This section maps to the evaluation dimensions defined in the problem statement and specifies concrete acceptance tests for each.

### 15.1 Valuation Logic (25%)

| Acceptance Test | Pass Condition |
|---|---|
| Circle rate floor enforcement | 100% of responses: `market_value_lower_bound ≥ circle_rate × carpet_area`. Zero exceptions. |
| Age depreciation direction | Properties with `age_years > 15` must have `median_value_per_sqft < median_value_per_sqft` of equivalent `age_years < 5` property in same locality. |
| IPI positive correlation | Increasing metro distance in synthetic test cases must monotonically decrease (or equal) the median market value, all else constant. |
| MAPE benchmark | On a held-out validation set of 50 synthetic but calibrated properties: MAPE ≤ 15%. |

### 15.2 Liquidity Modeling (25%)

| Acceptance Test | Pass Condition |
|---|---|
| RPI direction consistency | Properties with DISPUTED legal status must have RPI < 50 in 100% of test cases |
| TTL-RPI inverse relationship | As RPI decreases, TTL upper bound must monotonically increase across all standard residential test cases |
| Distress value < market value | `distress_value_upper < market_value_lower` must hold for 100% of responses |
| High-competition flag impact | `listing_density_score` in top quartile must extend TTL lower bound by at least 15 days vs. baseline |

### 15.3 Feature Depth (20%)

| Acceptance Test | Pass Condition |
|---|---|
| IPI coverage | All 6 amenity types (metro, CBD, school, hospital, highway, commercial hub) contribute to IPI calculation in 100% of non-null coordinate requests |
| Market activity proxy ingestion | Listing density score and absorption proxy are non-null in ≥ 85% of requests for covered cities |
| Legal signal propagation | `legal_status_indicator = DISPUTED` generates a CRITICAL risk flag in 100% of cases |

### 15.4 Practical Deployability (15%)

| Acceptance Test | Pass Condition |
|---|---|
| API response time | p95 latency ≤ 3 seconds under 50 concurrent users in load test |
| Input resilience | System returns a valid (possibly degraded) response for ≥ 90% of mandatory-only payloads with no optional fields |
| Error handling | All 6 defined error codes are exercised in integration tests and return the correct HTTP status |

### 15.5 Explainability (15%)

| Acceptance Test | Pass Condition |
|---|---|
| Driver coverage | 100% of SUCCESS responses include ≥ 3 `key_value_drivers` entries |
| INR impact directionality | All POSITIVE drivers have `approximate_inr_impact > 0`; all NEGATIVE drivers have `approximate_inr_impact < 0` |
| Collateral summary coherence | 100% of responses include a non-null `collateral_summary` string of 1–3 sentences |
| Risk flag taxonomy compliance | 100% of emitted `flag_code` values are members of the defined taxonomy table |

Phase 10 status note (2026-04-17):
- Acceptance checks for sections 15.1 to 15.5 are implemented in automated tests and should be executed through the standard `pytest` gate prior to release sign-off.

---

## 16. Open Questions & Assumptions

### 16.1 Assumptions

| ID | Assumption |
|---|---|
| A-01 | Circle rate data will be manually compiled and loaded into the DB for the MVP coverage cities (Pune, Mumbai, Bengaluru, Hyderabad, Delhi NCR) prior to launch. This data is publicly available from state SRO portals. |
| A-02 | A synthetic training dataset of approximately 5,000–10,000 calibrated property records will be constructed by the data science team using public listing data and research benchmarks. No proprietary transaction datasets are assumed. |
| A-03 | The MVP covers only residential property types (Apartment, Villa, Independent House, Plot). Commercial and Industrial are out of scope. |
| A-04 | The OpenStreetMap POI data is sufficiently accurate for IPI computation in Indian Tier 1 and Tier 2 cities. |
| A-05 | The `legal_status_indicator` field is a lender-provided self-declaration in the MVP. Full NLP-based title document verification is deferred to Phase 2. |
| A-06 | Google Maps Geocoding API budget is available for MVP; or Nominatim fallback is acceptable for the MVP accuracy targets. |

### 16.2 Open Questions

| ID | Question | Owner | Target Resolution |
|---|---|---|---|
| OQ-01 | What is the acceptable P95 latency for integration into the target LOS? The current target of 3 seconds should be validated with the lender integration team. | Product + Tech | Pre-build |
| OQ-02 | Should the API support batch mode (multiple properties in one request) for portfolio review use cases? | Product | Pre-build |
| OQ-03 | What are the specific coverage cities for the MVP launch? This determines circle rate data collection scope and OSM data pre-loading requirements. | Product | Pre-build |
| OQ-04 | What is the model retraining cadence? Monthly retraining on new listing snapshots is recommended; approval process with Credit Risk team needs to be defined. | Data Science + Credit Risk | Pre-launch |
| OQ-05 | How should the system behave for properties in areas with zero OSM POI data (very rural or peri-urban)? A degraded-mode output with a low confidence score and explicit `SPARSE_DATA_COVERAGE` flag is proposed. | Tech | Sprint 2 |
| OQ-06 | Is there an existing CERSAI API integration available through the lender's tech stack? If so, Phase 2 can leverage it for automated charge detection. | Tech + Legal | Phase 2 planning |

---

*End of Document*

**Document Version History:**

| Version | Date | Author | Changes |
|---|---|---|---|
| 1.0 | April 2026 | Product Team | Initial MVP PRD draft |