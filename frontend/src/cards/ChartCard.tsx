import { useState, type KeyboardEvent, type PointerEvent } from 'react'
import DataTable from './DataTable'
import { compact, label, show, ticks, type Value } from './format'

type Series = { name: string; values: (number | null)[] }

export type ChartData = {
  chart: 'bar' | 'line'
  x: string
  labels: string[]
  series: Series[]
  sql: string
}

const color = (index: number) => `var(--series-${index + 1})`

function range(series: Series[]): [number, number] {
  const numbers = series.flatMap((s) => s.values).filter((n) => n !== null)
  return [Math.min(...numbers), Math.max(...numbers)]
}

function Bars({ labels, series }: ChartData) {
  const [low, high] = range(series)
  const start = Math.min(0, low)
  const size = Math.max(0, high) - start || 1
  return (
    <ul className="bars">
      {labels.map((name, row) => (
        <li key={name}>
          <span className="bar-label" title={name}>{name}</span>
          <div>
            {series.map((s, i) => {
              const value = s.values[row]
              const width = (Math.abs(value ?? 0) / size) * 100
              const left = ((Math.min(0, value ?? 0) - start) / size) * 100
              return (
                <div key={s.name} className="bar" title={`${label(s.name)}: ${show(value)}`}>
                  <div className="track">
                    <span
                      className={(value ?? 0) < 0 ? 'fill below' : 'fill'}
                      style={{ left: `${left}%`, width: `${width}%`, background: color(i) }}
                    />
                  </div>
                  <span className="bar-value">{value === null ? '–' : compact(value)}</span>
                </div>
              )
            })}
          </div>
        </li>
      ))}
    </ul>
  )
}

const W = 380
const H = 210
const PLOT = { left: 48, right: 368, top: 10, bottom: 182 }

/** Real dates are spaced by time, so a missing month shows as a wider gap. */
function positions(labels: string[]) {
  const times = labels.map((text) => (/^\d{4}-\d\d/.test(text) ? Date.parse(text.replace(' ', 'T')) : NaN))
  const values = times.some(Number.isNaN) ? labels.map((_, i) => i) : times
  const low = Math.min(...values)
  const size = Math.max(...values) - low || 1
  return values.map((v) => PLOT.left + ((v - low) / size) * (PLOT.right - PLOT.left))
}

function Lines({ labels, series, x }: ChartData) {
  const [active, setActive] = useState<number | null>(null)
  const xs = positions(labels)
  const marks = ticks(...range(series))
  const [low, high] = [marks[0], marks[marks.length - 1]]
  const y = (value: number) =>
    PLOT.bottom - ((value - low) / (high - low)) * (PLOT.bottom - PLOT.top)
  const middle = Math.floor((labels.length - 1) / 2)
  const shown = labels.length > 2 ? [0, middle, labels.length - 1] : [0, labels.length - 1]

  function point(event: PointerEvent<SVGSVGElement>) {
    const box = event.currentTarget.getBoundingClientRect()
    const at = ((event.clientX - box.left) / box.width) * W
    setActive(xs.reduce((best, v, i) => (Math.abs(v - at) < Math.abs(xs[best] - at) ? i : best), 0))
  }

  function move(event: KeyboardEvent) {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key]
    if (!step) return
    event.preventDefault()
    setActive((now) => Math.min(labels.length - 1, Math.max(0, (now ?? -1) + step)))
  }

  // A missing value breaks the line instead of being drawn as zero.
  const path = (values: Series['values']) =>
    values.map((v, i) =>
      v === null ? '' : `${i === 0 || values[i - 1] === null ? 'M' : 'L'}${xs[i]} ${y(v)}`,
    ).join('')

  return (
    <div className="line-chart">
      <svg
        viewBox={`0 0 ${W} ${H}`}
        role="img"
        aria-label={`Line chart by ${label(x)}. Use the left and right arrow keys to read the values.`}
        tabIndex={0}
        onPointerMove={point}
        onPointerLeave={() => setActive(null)}
        onKeyDown={move}
        onBlur={() => setActive(null)}
      >
        {marks.map((mark) => (
          <g key={mark}>
            <line className="grid" x1={PLOT.left} x2={PLOT.right} y1={y(mark)} y2={y(mark)} />
            <text x={PLOT.left - 6} y={y(mark) + 4} textAnchor="end">{compact(mark)}</text>
          </g>
        ))}
        {shown.map((i) => (
          <text
            key={i}
            x={xs[i]}
            y={H - 8}
            textAnchor={i === 0 ? 'start' : i === labels.length - 1 ? 'end' : 'middle'}
          >
            {labels[i].slice(0, 12)}
          </text>
        ))}
        {active !== null && (
          <line className="cross" x1={xs[active]} x2={xs[active]} y1={PLOT.top} y2={PLOT.bottom} />
        )}
        {series.map((s, i) => (
          <g key={s.name}>
            <path d={path(s.values)} style={{ stroke: color(i) }} />
            {s.values.map((v, at) =>
              v !== null && (at === active || labels.length <= 12 || at === labels.length - 1) ? (
                <circle key={at} cx={xs[at]} cy={y(v)} r={4} style={{ fill: color(i) }} />
              ) : null,
            )}
          </g>
        ))}
      </svg>
      <p className="readout" aria-live="polite">
        {active === null ? (
          <span className="hint">Point at the chart to read the values.</span>
        ) : (
          <>
            {labels[active]}
            {series.map((s, i) => (
              <span key={s.name}>
                <i style={{ background: color(i) }} />
                <strong>{show(s.values[active])}</strong> {label(s.name)}
              </span>
            ))}
          </>
        )}
      </p>
    </div>
  )
}

export default function ChartCard({ data }: { data: ChartData }) {
  const columns = [data.x, ...data.series.map((s) => s.name)]
  const rows: Value[][] = data.labels.map((name, i) => [name, ...data.series.map((s) => s.values[i])])
  return (
    <>
      {data.series.length > 1 ? (
        <ul className="legend">
          {data.series.map((s, i) => (
            <li key={s.name}><i style={{ background: color(i) }} />{label(s.name)}</li>
          ))}
        </ul>
      ) : (
        <p className="hint">{label(data.series[0].name)}</p>
      )}
      {data.chart === 'line' ? <Lines {...data} /> : <Bars {...data} />}
      <details>
        <summary>Numbers and how they were calculated</summary>
        <DataTable columns={columns} rows={rows} />
        <pre>{data.sql}</pre>
      </details>
    </>
  )
}
