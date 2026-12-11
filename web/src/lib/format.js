export const usd = (v) => (v == null ? '–' : `$${Math.round(v).toLocaleString('en-US')}`)
export const int = (v) => (v == null ? '–' : Math.round(v).toLocaleString('en-US'))
export const pct = (v) => `${v > 0 ? '+' : ''}${v.toFixed(0)}%`

// Price slider uses a log scale: position 0..100 -> $min..$max
export const posToPrice = (pos, min, max) => Math.round(min * Math.pow(max / min, pos / 100))
export const priceToPos = (price, min, max) => (100 * Math.log(price / min)) / Math.log(max / min)

// Quantile breaks (n-1 values) for a list of numbers
export function quantileBreaks(values, n) {
  const v = [...values].sort((a, b) => a - b)
  return Array.from({ length: n - 1 }, (_, i) => v[Math.floor(((i + 1) / n) * (v.length - 1))])
}
