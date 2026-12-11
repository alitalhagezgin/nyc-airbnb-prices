import { FILL_RAMP, NO_DATA, POINT_RAMP } from '../config.js'
import { posToPrice, priceToPos, usd } from '../lib/format.js'

function Segmented({ label, value, onChange, options }) {
  return (
    <div className="segmented" role="radiogroup" aria-label={label}>
      {options.map(([v, text]) => (
        <button key={v} type="button" role="radio" aria-checked={value === v}
          className={value === v ? 'on' : ''} onClick={() => onChange(v)}>
          {text}
        </button>
      ))}
    </div>
  )
}

function Legend({ title, ramp, breaks, extra }) {
  const labels = ramp.map((_, i) => {
    if (i === 0) return `< ${usd(breaks[0])}`
    if (i === ramp.length - 1) return `${usd(breaks[i - 1])}+`
    return `${usd(breaks[i - 1])}–${usd(breaks[i])}`
  })
  return (
    <div className="legend">
      <div className="label">{title}</div>
      <ul>
        {ramp.map((c, i) => (
          <li key={c}><span className="swatch" style={{ background: c }} />{labels[i]}</li>
        ))}
        {extra && <li><span className="swatch" style={{ background: extra.color }} />{extra.label}</li>}
      </ul>
    </div>
  )
}

export default function Controls(p) {
  const lo = priceToPos(p.priceRange[0], p.priceMin, p.priceMax)
  const hi = priceToPos(p.priceRange[1], p.priceMin, p.priceMax)
  const setLo = (pos) => p.setPriceRange([Math.min(posToPrice(pos, p.priceMin, p.priceMax), p.priceRange[1]), p.priceRange[1]])
  const setHi = (pos) => p.setPriceRange([p.priceRange[0], Math.max(posToPrice(pos, p.priceMin, p.priceMax), p.priceRange[0])])
  const isListings = p.layer === 'listings'

  return (
    <section className={`controls ${p.open ? 'open' : ''}`}>
      <button type="button" className="controls-toggle" onClick={p.onToggle} aria-expanded={p.open}>
        {p.open ? 'Hide filters' : 'Filters & legend'}
      </button>
      <div className="controls-body">
        <Segmented label="Map layer" value={p.layer} onChange={p.setLayer}
          options={[['listings', 'Listings'], ['neighbourhoods', 'Neighbourhoods']]} />

        {!isListings && (
          <Segmented label="Neighbourhood metric" value={p.metric} onChange={p.setMetric}
            options={[['median_price', 'Median price'], ['median_price_per_guest', 'Per guest']]} />
        )}

        <label className="field">
          <span className="label">Borough</span>
          <select value={p.borough} onChange={(e) => p.setBorough(e.target.value)}>
            <option value="All">All boroughs</option>
            {p.boroughs.map((b) => <option key={b}>{b}</option>)}
          </select>
        </label>

        {isListings && (
          <>
            <label className="field">
              <span className="label">Room type</span>
              <select value={p.roomType} onChange={(e) => p.setRoomType(e.target.value)}>
                <option value="All">All room types</option>
                {p.roomTypes.map((r) => <option key={r}>{r}</option>)}
              </select>
            </label>

            <div className="field">
              <span className="label" id="price-label">
                Nightly price <b>{usd(p.priceRange[0])} – {usd(p.priceRange[1])}</b>
              </span>
              <div className="range">
                <div className="range-track" />
                <div className="range-fill" style={{ left: `${lo}%`, right: `${100 - hi}%` }} />
                <input type="range" min="0" max="100" step="0.5" value={lo} aria-label="Minimum price"
                  onChange={(e) => setLo(+e.target.value)} />
                <input type="range" min="0" max="100" step="0.5" value={hi} aria-label="Maximum price"
                  onChange={(e) => setHi(+e.target.value)} />
              </div>
            </div>

            <p className="count">{p.visibleCount.toLocaleString('en-US')} listings shown</p>
            <Legend title="Nightly price (quintiles)" ramp={POINT_RAMP} breaks={p.priceBreaks} />
          </>
        )}

        {!isListings && (
          <Legend
            title={p.metric === 'median_price' ? 'Median nightly price' : 'Median price per guest'}
            ramp={FILL_RAMP} breaks={p.fillBreaks}
            extra={{ color: NO_DATA, label: 'Fewer than 5 listings' }}
          />
        )}
        <p className="hint">Click {isListings ? 'a listing' : 'a neighbourhood'} for details.</p>
      </div>
    </section>
  )
}
