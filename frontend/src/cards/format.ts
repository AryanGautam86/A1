export type Value = string | number | boolean | null

const full = new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 })
const short = new Intl.NumberFormat(undefined, { notation: 'compact', maximumFractionDigits: 2 })

export const label = (name: string) => name.replaceAll('_', ' ').trim()
export const compact = (value: number) =>
  Math.abs(value) < 10_000 ? full.format(value) : short.format(value)

export function show(value: Value) {
  if (value === null) return '–'
  return typeof value === 'number' ? full.format(value) : String(value)
}

/** Round axis values that cover the range, such as 0, 50, 100. */
export function ticks(low: number, high: number): number[] {
  const rough = (high - low || Math.abs(high) || 1) / 4
  const power = 10 ** Math.floor(Math.log10(rough))
  const step = [1, 2, 2.5, 5, 10].map((n) => n * power).find((n) => n >= rough) ?? rough
  const first = Math.floor(low / step)
  const last = Math.max(Math.ceil(high / step), first + 1)
  return Array.from({ length: last - first + 1 }, (_, i) => Number(((first + i) * step).toPrecision(12)))
}
