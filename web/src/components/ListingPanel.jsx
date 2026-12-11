import { DOWN, UP } from '../config.js'
import { pct, usd } from '../lib/format.js'
import PanelHeader from './PanelHeader.jsx'

function verdict(price, predicted) {
  const diff = (price / predicted - 1) * 100
  if (Math.abs(diff) < 5) return { text: 'Priced in line with what the model expects', diff }
  return { text: `Priced ${Math.abs(diff).toFixed(0)}% ${diff > 0 ? 'above' : 'below'} what the model expects`, diff }
}

function Arrow({ up }) {
  return (
    <svg viewBox="0 0 12 12" width="12" height="12" aria-hidden="true">
      <path d={up ? 'M6 2l4 6H2z' : 'M6 10l4-6H2z'} fill={up ? UP : DOWN} />
    </svg>
  )
}

export default function ListingPanel({ listing: l, baseline, onClose }) {
  const v = verdict(l.price, l.predicted_price)
  return (
    <div className="panel-content">
      <PanelHeader eyebrow={`${l.neighbourhood}, ${l.borough}`} title={l.name || 'Untitled listing'} onClose={onClose} />
      <p className="meta">
        {l.room_type} · {l.accommodates} guest{l.accommodates === 1 ? '' : 's'} ·{' '}
        {l.review_scores_rating != null ? `★ ${l.review_scores_rating.toFixed(2)}` : 'No reviews yet'}
      </p>

      <div className="stats">
        <div className="stat">
          <div className="label">Listed price</div>
          <div className="value">{usd(l.price)}</div>
          <div className="muted">per night</div>
        </div>
        <div className="stat">
          <div className="label">Model expects</div>
          <div className="value">{usd(l.predicted_price)}</div>
          <div className="muted">per night</div>
        </div>
      </div>
      <p className="verdict">{v.text}.</p>

      <h3>Top factors</h3>
      <p className="muted small">
        Largest SHAP contributions, relative to a typical NYC listing (~{usd(baseline)}).
      </p>
      <ul className="factors">
        {l.top_factors.map((f) => (
          <li key={f.feature_label}>
            <Arrow up={f.effect_pct >= 0} />
            <div className="factor-text">
              <span>{f.feature_label}</span>
              <span className="muted">{f.value_display}</span>
            </div>
            <span className="factor-pct">{pct(f.effect_pct)}</span>
          </li>
        ))}
      </ul>
      <p className="muted small">
        <Arrow up /> pushes the price up · <Arrow /> pushes it down
      </p>

      <a className="btn btn-primary" href={l.url} target="_blank" rel="noreferrer">View listing on Airbnb ↗</a>
    </div>
  )
}
