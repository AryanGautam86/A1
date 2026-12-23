import DataTable from './DataTable'
import type { Value } from './format'

export type TableData = { columns: string[]; rows: Value[][]; more: boolean; sql: string }

export default function TableCard({ data }: { data: TableData }) {
  return (
    <>
      <DataTable columns={data.columns} rows={data.rows} />
      {data.more && <p className="hint">Only the first {data.rows.length} rows are shown.</p>}
      <details>
        <summary>How this was calculated</summary>
        <pre>{data.sql}</pre>
      </details>
    </>
  )
}
