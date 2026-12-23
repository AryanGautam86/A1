import { useState } from 'react'
import { label, show, type Value } from './format'

const FIRST_ROWS = 8

export default function DataTable({ columns, rows }: { columns: string[]; rows: Value[][] }) {
  const [all, setAll] = useState(false)
  const numeric = columns.map((_, i) => rows.every((row) => row[i] === null || typeof row[i] === 'number'))
  // A year is a name, not an amount, so it has no thousands separator.
  const isYear = columns.map((name) => /year/i.test(name))
  return (
    <>
      <div className="table" tabIndex={0} role="region" aria-label="Table">
        <table>
          <thead>
            <tr>
              {columns.map((name, i) => (
                <th key={i} scope="col" className={numeric[i] ? 'number' : undefined}>{label(name)}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(all ? rows : rows.slice(0, FIRST_ROWS)).map((row, r) => (
              <tr key={r}>
                {row.map((value, i) => (
                  <td key={i} className={numeric[i] ? 'number' : undefined}>
                    {isYear[i] && value !== null ? String(value) : show(value)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows.length > FIRST_ROWS && (
        <button type="button" className="small" onClick={() => setAll(!all)}>
          {all ? 'Show fewer rows' : `Show all ${rows.length} rows`}
        </button>
      )}
    </>
  )
}
