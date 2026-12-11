import { usd } from '../lib/format.js'
import PanelHeader from './PanelHeader.jsx'

export default function NeighbourhoodPanel({ nbhd: n, minCount, onClose }) {
  const enough = n.listing_count >= minCount
  return (
    <div className="panel-content">
      <PanelHeader eyebrow={n.neighbourhood_group} title={n.neighbourhood} onClose={onClose} />
      {n.listing_count === 0 ? (
        <p className="muted">No priced listings in this neighbourhood after cleaning.</p>
      ) : (
        <>
          <div className="stats">
            <div className="stat">
              <div className="label">Median price</div>
              <div className="value">{usd(n.median_price)}</div>
              <div className="muted">per night</div>
            </div>
            <div className="stat">
              <div className="label">Per guest</div>
              <div className="value">{usd(n.median_price_per_guest)}</div>
              <div className="muted">median</div>
            </div>
          </div>
          <p className="meta">{n.listing_count.toLocaleString('en-US')} listing{n.listing_count === 1 ? '' : 's'} with a price</p>
          {!enough && <p className="muted small">Fewer than {minCount} listings: the median is unstable, so it is greyed out on the map.</p>}
        </>
      )}
    </div>
  )
}
