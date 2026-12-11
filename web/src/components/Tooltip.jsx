import { usd } from '../lib/format.js'

export default function Tooltip({ hover, metric, minCount }) {
  const p = hover.props
  const style = { left: hover.x + 12, top: hover.y + 12 }
  if (hover.layer === 'listings') {
    return (
      <div className="tooltip" style={style}>
        <b>{usd(p.price)}</b> / night
        <div className="muted">{p.room_type} · {p.neighbourhood}</div>
      </div>
    )
  }
  return (
    <div className="tooltip" style={style}>
      <b>{p.neighbourhood}</b>
      <div className="muted">
        {p.listing_count >= minCount
          ? `${usd(p[metric])} ${metric === 'median_price' ? 'median' : 'median per guest'} · ${p.listing_count} listings`
          : `${p.listing_count} listing${p.listing_count === 1 ? '' : 's'}`}
      </div>
    </div>
  )
}
