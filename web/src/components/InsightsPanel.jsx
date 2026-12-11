import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { usd } from '../lib/format.js'
import PanelHeader from './PanelHeader.jsx'

const BAR = '#257de0'

function ImportanceTooltip({ active, payload }) {
  if (!active || !payload?.length) return null
  const d = payload[0].payload
  return (
    <div className="tooltip static">
      <b>{d.label}</b>
      <div className="muted">mean |SHAP| {d.mean_abs_shap.toFixed(3)} (≈ ±{((Math.exp(d.mean_abs_shap) - 1) * 100).toFixed(0)}% price)</div>
    </div>
  )
}

export default function InsightsPanel({ summary: s, onClose }) {
  const m = s.metrics
  const rows = [
    ['LightGBM', m.lightgbm_spatial_cv, m.lightgbm_random_cv],
    ['Ridge (baseline)', m.ridge_spatial_cv, m.ridge_random_cv],
  ]
  return (
    <div className="panel-content">
      <PanelHeader eyebrow="Model explanation" title="What drives price?" onClose={onClose} />

      <h3>Key insights</h3>
      <ul className="insights">
        {s.insights.map((t) => <li key={t}>{t}</li>)}
      </ul>

      <h3>Global feature importance</h3>
      <p className="muted small">Mean absolute SHAP value of the LightGBM model (log price). Longer bar = bigger average effect on price.</p>
      <div className="chart" role="img" aria-label="Bar chart of the 15 most important features">
        <ResponsiveContainer width="100%" height={s.feature_importance.length * 24 + 10}>
          <BarChart data={s.feature_importance} layout="vertical" margin={{ top: 0, right: 12, bottom: 0, left: 0 }}>
            <XAxis type="number" hide />
            <YAxis type="category" dataKey="label" width={170} tickLine={false} axisLine={false}
              tick={{ fontSize: 12, fill: '#444' }} interval={0} />
            <Tooltip content={<ImportanceTooltip />} cursor={{ fill: 'rgba(0,0,0,0.04)' }} />
            <Bar dataKey="mean_abs_shap" fill={BAR} radius={[0, 4, 4, 0]} barSize={14} isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>

      <h3>Model accuracy</h3>
      <table className="metrics">
        <thead>
          <tr><th /><th colSpan="2">Spatial CV</th><th colSpan="2">Random CV</th></tr>
          <tr><th>Model</th><th>R²</th><th>MAE</th><th>R²</th><th>MAE</th></tr>
        </thead>
        <tbody>
          {rows.map(([name, sp, rd]) => (
            <tr key={name}>
              <td>{name}</td>
              <td>{sp.r2_log.toFixed(2)}</td><td>{usd(sp.mae_usd)}</td>
              <td>{rd.r2_log.toFixed(2)}</td><td>{usd(rd.mae_usd)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="muted small">
        R² on log price, MAE in dollars per night, 5-fold CV. Spatial CV holds out whole neighbourhoods,
        so the model is scored on areas it has never seen.
      </p>

      <h3>Median price by borough</h3>
      <table className="metrics">
        <thead><tr><th>Borough</th><th>Median</th><th>Listings</th></tr></thead>
        <tbody>
          {s.borough_medians.map((b) => (
            <tr key={b.borough}><td>{b.borough}</td><td>{usd(b.median_price)}</td><td>{b.listing_count.toLocaleString('en-US')}</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
