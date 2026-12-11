import { useCallback, useEffect, useMemo, useState } from 'react'
import Map, { AttributionControl, Layer, NavigationControl, Source } from 'react-map-gl/maplibre'
import Controls from './components/Controls.jsx'
import InsightsPanel from './components/InsightsPanel.jsx'
import ListingPanel from './components/ListingPanel.jsx'
import NeighbourhoodPanel from './components/NeighbourhoodPanel.jsx'
import Tooltip from './components/Tooltip.jsx'
import {
  BASEMAP_STYLE, DATA_URL, FILL_RAMP, INITIAL_VIEW, MIN_LISTINGS_FOR_MEDIAN, NO_DATA, POINT_RAMP, REPO_URL,
} from './config.js'
import { quantileBreaks } from './lib/format.js'

const isMobile = () => window.matchMedia('(max-width: 720px)').matches

// MapLibre "step" expression: ramp[0] below breaks[0], ramp[i] from breaks[i-1]
const stepColor = (prop, breaks, ramp) => ['step', ['get', prop], ramp[0], ...breaks.flatMap((b, i) => [b, ramp[i + 1]])]

export default function App() {
  const [listings, setListings] = useState(null)
  const [nbhds, setNbhds] = useState(null)
  const [summary, setSummary] = useState(null)
  const [error, setError] = useState(null)

  const [layer, setLayer] = useState('listings') // 'listings' | 'neighbourhoods'
  const [metric, setMetric] = useState('median_price') // or 'median_price_per_guest'
  const [borough, setBorough] = useState('All')
  const [roomType, setRoomType] = useState('All')
  const [priceRange, setPriceRange] = useState(null) // [lo, hi] in USD

  const [selected, setSelected] = useState(null) // { kind, id }
  const [hover, setHover] = useState(null)
  const [insightsOpen, setInsightsOpen] = useState(() => !isMobile())
  const [controlsOpen, setControlsOpen] = useState(() => !isMobile())

  useEffect(() => {
    const get = (f) => fetch(`${DATA_URL}/${f}`).then((r) => {
      if (!r.ok) throw new Error(`${f}: HTTP ${r.status}`)
      return r.json()
    })
    Promise.all([get('listings.geojson'), get('neighbourhoods.geojson'), get('model_summary.json')])
      .then(([l, n, s]) => {
        setListings(l)
        setNbhds(n)
        setSummary(s)
        setPriceRange([s.price_cutoffs.min, s.price_cutoffs.max])
      })
      .catch((e) => setError(e.message))
  }, [])

  const byId = useMemo(() => {
    const m = new globalThis.Map()
    listings?.features.forEach((f) => m.set(f.properties.id, f.properties))
    return m
  }, [listings])

  const options = useMemo(() => {
    if (!listings) return { boroughs: [], roomTypes: [] }
    const uniq = (k) => [...new Set(listings.features.map((f) => f.properties[k]))].sort()
    return { boroughs: uniq('borough'), roomTypes: uniq('room_type') }
  }, [listings])

  const priceMax = summary?.price_cutoffs.max
  const listingFilter = useMemo(() => {
    if (!priceRange) return null
    const f = ['all', ['>=', ['get', 'price'], priceRange[0]]]
    if (priceRange[1] < priceMax) f.push(['<=', ['get', 'price'], priceRange[1]])
    if (borough !== 'All') f.push(['==', ['get', 'borough'], borough])
    if (roomType !== 'All') f.push(['==', ['get', 'room_type'], roomType])
    return f
  }, [priceRange, priceMax, borough, roomType])

  const visibleCount = useMemo(() => {
    if (!listings || !priceRange) return 0
    return listings.features.reduce((n, { properties: p }) => n + (
      p.price >= priceRange[0] && (priceRange[1] >= priceMax || p.price <= priceRange[1])
      && (borough === 'All' || p.borough === borough)
      && (roomType === 'All' || p.room_type === roomType) ? 1 : 0), 0)
  }, [listings, priceRange, priceMax, borough, roomType])

  // Choropleth classes: quantiles over neighbourhoods with enough listings for a stable median
  const fillBreaks = useMemo(() => {
    if (!nbhds) return []
    const vals = nbhds.features
      .filter((f) => f.properties.listing_count >= MIN_LISTINGS_FOR_MEDIAN)
      .map((f) => f.properties[metric])
    return quantileBreaks(vals, FILL_RAMP.length)
  }, [nbhds, metric])

  const nbhdFilter = borough === 'All' ? ['all'] : ['==', ['get', 'neighbourhood_group'], borough]

  const onClick = useCallback((e) => {
    setHover(null)
    const f = e.features?.[0]
    if (!f) return setSelected(null)
    if (f.layer.id === 'listings') setSelected({ kind: 'listing', id: f.properties.id })
    else setSelected({ kind: 'neighbourhood', id: f.properties.neighbourhood })
  }, [])

  const onHover = useCallback((e) => {
    const f = e.features?.[0]
    setHover(f ? { x: e.point.x, y: e.point.y, layer: f.layer.id, props: f.properties } : null)
  }, [])

  const selectedListing = selected?.kind === 'listing' ? byId.get(selected.id) : null
  const selectedNbhd = selected?.kind === 'neighbourhood'
    ? nbhds?.features.find((f) => f.properties.neighbourhood === selected.id)?.properties
    : null

  const panel = selectedListing
    ? <ListingPanel listing={selectedListing} baseline={summary.baseline_price} onClose={() => setSelected(null)} />
    : selectedNbhd
      ? <NeighbourhoodPanel nbhd={selectedNbhd} minCount={MIN_LISTINGS_FOR_MEDIAN} onClose={() => setSelected(null)} />
      : insightsOpen && summary
        ? <InsightsPanel summary={summary} onClose={() => setInsightsOpen(false)} />
        : null

  return (
    <div className="app">
      <header className="header">
        <div className="title">
          <h1>What makes an Airbnb expensive?</h1>
          <p>
            {summary ? `${summary.n_listings.toLocaleString('en-US')} New York City listings · snapshot ${summary.snapshot_date}` : 'Loading…'}
          </p>
        </div>
        <div className="header-actions">
          <button
            type="button"
            className={`btn ${insightsOpen && !selected ? 'btn-active' : ''}`}
            aria-pressed={insightsOpen && !selected}
            onClick={() => { setSelected(null); setInsightsOpen((o) => !(o && !selected)) }}
          >
            <span className="long">What drives price?</span><span className="short">Insights</span>
          </button>
          <a className="btn btn-icon" href={REPO_URL} target="_blank" rel="noreferrer" aria-label="GitHub repository" title="GitHub repository">
            <svg viewBox="0 0 16 16" width="18" height="18" aria-hidden="true"><path fill="currentColor" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z" /></svg>
          </a>
        </div>
      </header>

      <main className="map-wrap">
        {error && <div className="error">Could not load the map data ({error}). Try reloading the page.</div>}
        <Map
          initialViewState={{ ...INITIAL_VIEW, zoom: isMobile() ? INITIAL_VIEW.zoom - 0.8 : INITIAL_VIEW.zoom }}
          mapStyle={BASEMAP_STYLE}
          interactiveLayerIds={layer === 'listings' ? ['listings'] : ['nbhd-fill']}
          onClick={onClick}
          onMouseMove={onHover}
          onMouseLeave={() => setHover(null)}
          cursor={hover ? 'pointer' : 'grab'}
          minZoom={9}
          maxBounds={[[-74.6, 40.35], [-73.4, 41.1]]}
          attributionControl={false}
        >
          {/* bottom-left: the right side is taken by the detail panel */}
          <NavigationControl position="bottom-left" showCompass={false} />
          <AttributionControl position="bottom-left" compact />

          {nbhds && (
            <Source id="nbhds" type="geojson" data={nbhds}>
              <Layer
                id="nbhd-fill"
                type="fill"
                filter={nbhdFilter}
                layout={{ visibility: layer === 'neighbourhoods' ? 'visible' : 'none' }}
                paint={{
                  'fill-color': ['case',
                    ['<', ['get', 'listing_count'], MIN_LISTINGS_FOR_MEDIAN], NO_DATA,
                    stepColor(metric, fillBreaks, FILL_RAMP)],
                  'fill-opacity': 0.8,
                }}
              />
              <Layer
                id="nbhd-line"
                type="line"
                filter={nbhdFilter}
                layout={{ visibility: layer === 'neighbourhoods' ? 'visible' : 'none' }}
                paint={{ 'line-color': '#ffffff', 'line-width': 0.8 }}
              />
              <Layer
                id="nbhd-selected"
                type="line"
                filter={['==', ['get', 'neighbourhood'], selectedNbhd?.neighbourhood ?? '']}
                layout={{ visibility: layer === 'neighbourhoods' ? 'visible' : 'none' }}
                paint={{ 'line-color': '#191919', 'line-width': 2.5 }}
              />
            </Source>
          )}

          {listings && summary && listingFilter && (
            <Source id="listings" type="geojson" data={listings}>
              <Layer
                id="listings"
                type="circle"
                filter={listingFilter}
                layout={{ visibility: layer === 'listings' ? 'visible' : 'none' }}
                paint={{
                  'circle-color': stepColor('price', summary.price_quantiles, POINT_RAMP),
                  'circle-radius': ['interpolate', ['linear'], ['zoom'], 9, 1.6, 12, 3.5, 15, 6, 18, 10],
                  'circle-stroke-color': '#ffffff',
                  'circle-stroke-width': ['interpolate', ['linear'], ['zoom'], 11, 0, 13, 1],
                  'circle-opacity': 0.9,
                }}
              />
              <Layer
                id="listing-selected"
                type="circle"
                filter={['==', ['get', 'id'], selectedListing?.id ?? '']}
                layout={{ visibility: layer === 'listings' ? 'visible' : 'none' }}
                paint={{
                  'circle-color': 'rgba(0,0,0,0)',
                  'circle-radius': ['interpolate', ['linear'], ['zoom'], 9, 7, 15, 12, 18, 16],
                  'circle-stroke-color': '#191919',
                  'circle-stroke-width': 2.5,
                }}
              />
            </Source>
          )}
        </Map>

        {hover && <Tooltip hover={hover} metric={metric} minCount={MIN_LISTINGS_FOR_MEDIAN} />}

        {summary && priceRange && (
          <Controls
            open={controlsOpen}
            onToggle={() => setControlsOpen((o) => !o)}
            layer={layer} setLayer={(l) => { setLayer(l); setSelected(null) }}
            metric={metric} setMetric={setMetric}
            borough={borough} setBorough={setBorough} boroughs={options.boroughs}
            roomType={roomType} setRoomType={setRoomType} roomTypes={options.roomTypes}
            priceRange={priceRange} setPriceRange={setPriceRange}
            priceMin={summary.price_cutoffs.min} priceMax={priceMax}
            visibleCount={visibleCount}
            priceBreaks={summary.price_quantiles}
            fillBreaks={fillBreaks}
          />
        )}

        {panel && <aside key={selected ? `${selected.kind}:${selected.id}` : "insights"} className="panel" aria-live="polite">{panel}</aside>}
      </main>

      <footer className="footer">
        Data:&nbsp;<a href="https://insideairbnb.com/" target="_blank" rel="noreferrer">Inside Airbnb</a> (CC BY 4.0)
        {summary && <> · snapshot {summary.snapshot_date}</>}<span className="long">&nbsp;· Model: LightGBM + SHAP</span>
      </footer>
    </div>
  )
}
