import GlassCard from "./GlassCard";
import StatTile from "./StatTile";
import StatusBadge from "./StatusBadge";
import { formatDurationMs, formatINR, formatPercent, toTitleFromSnake } from "../utils/format";

function stageTimingRows(stageTimings = {}) {
  return Object.entries(stageTimings).map(([stage, ms]) => ({
    stage: toTitleFromSnake(stage),
    value: formatDurationMs(ms),
  }));
}

export default function ValuationResultPanel({ result }) {
  if (!result) {
    return null;
  }

  const market = result.market_value_range || {};
  const distress = result.distress_value_range || {};
  const ttl = result.estimated_time_to_liquidate_days || {};

  const stageRows = stageTimingRows(result.stage_timings);

  return (
    <div className="results-grid">
      <GlassCard title="Collateral Summary" subtitle={`Request ID: ${result.request_id}`}>
        <p className="summary-text">{result.collateral_summary}</p>
        <div className="summary-badges">
          <StatusBadge label={result.status} variant="SUCCESS" />
          <StatusBadge
            label={result.rpi_classification || "N/A"}
            variant={result.requires_manual_review ? "HIGH" : "SUCCESS"}
          />
          <StatusBadge
            label={result.requires_manual_review ? "Manual Review" : "Straight Through"}
            variant={result.requires_manual_review ? "HIGH" : "LOW"}
          />
        </div>
      </GlassCard>

      <section className="stat-grid">
        <StatTile
          label="Median Market Value"
          value={formatINR(market.median_estimate_inr)}
          helper={`${formatINR(market.lower_bound_inr)} to ${formatINR(market.upper_bound_inr)}`}
          tone="accent"
        />
        <StatTile
          label="Distress Range"
          value={`${formatINR(distress.lower_bound_inr)} to ${formatINR(distress.upper_bound_inr)}`}
          helper={`Discount: ${distress.liquidity_discount_applied_pct || 0}%`}
          tone="warning"
        />
        <StatTile
          label="Resale Potential Index"
          value={`${result.resale_potential_index ?? "--"} / 100`}
          helper={result.rpi_classification}
          tone="success"
        />
        <StatTile
          label="Confidence"
          value={formatPercent(result.confidence_score || 0, 0)}
          helper={`TTL: ${ttl.lower_bound || "--"}-${ttl.upper_bound || "--"} days`}
          tone="info"
        />
      </section>

      <div className="two-col-grid">
        <GlassCard title="Key Value Drivers" subtitle="Top model contributors">
          <ul className="list-stack">
            {(result.key_value_drivers || []).map((driver, index) => (
              <li key={`${driver.driver}-${index}`} className="list-row">
                <div>
                  <p className="list-title">{toTitleFromSnake(driver.driver)}</p>
                  <p className="list-desc">{driver.description}</p>
                </div>
                <div className={driver.direction === "NEGATIVE" ? "value-neg" : "value-pos"}>
                  {formatINR(driver.approximate_inr_impact)}
                </div>
              </li>
            ))}
          </ul>
        </GlassCard>

        <GlassCard title="Risk Flags" subtitle="Decision-support warnings">
          <ul className="list-stack">
            {(result.risk_flags || []).map((flag, index) => (
              <li key={`${flag.flag_code}-${index}`} className="list-row">
                <div>
                  <p className="list-title">{toTitleFromSnake(flag.flag_code)}</p>
                  <p className="list-desc">{flag.description}</p>
                </div>
                <StatusBadge label={flag.severity} variant={flag.severity} />
              </li>
            ))}
          </ul>
        </GlassCard>
      </div>

      <div className="two-col-grid">
        <GlassCard title="Model Metadata">
          <dl className="kv-list">
            {Object.entries(result.model_metadata || {}).map(([key, value]) => (
              <div key={key}>
                <dt>{toTitleFromSnake(key)}</dt>
                <dd>{String(value)}</dd>
              </div>
            ))}
          </dl>
        </GlassCard>

        <GlassCard title="Stage Timings" subtitle={`Total: ${formatDurationMs(result.total_elapsed_ms)}`}>
          <ul className="list-stack">
            {stageRows.map((row) => (
              <li key={row.stage} className="list-row">
                <p className="list-title">{row.stage}</p>
                <p className="list-title">{row.value}</p>
              </li>
            ))}
          </ul>
        </GlassCard>
      </div>
    </div>
  );
}
