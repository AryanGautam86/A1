import { useEffect, useState } from 'react'
import { deleteFile, getFiles, type DataFile } from '../../lib/api'
import AddFile from './AddFile'

const size = (bytes: number) =>
  bytes < 1_000_000 ? `${Math.max(1, Math.round(bytes / 1000))} KB` : `${(bytes / 1_000_000).toFixed(1)} MB`

const message = (error: unknown) => (error instanceof Error ? error.message : 'Something went wrong.')

export default function FilesPage() {
  const [files, setFiles] = useState<DataFile[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [deleting, setDeleting] = useState<string | null>(null)

  useEffect(() => {
    getFiles().then(setFiles).catch((problem) => setError(message(problem)))
  }, [])

  async function remove(id: string) {
    setError(null)
    try {
      await deleteFile(id)
      setFiles((list) => list && list.filter((file) => file.id !== id))
    } catch (problem) {
      setError(message(problem))
    }
    setDeleting(null)
  }

  return (
    <section className="memory" aria-label="Files">
      <p>Add a CSV, Excel (.xlsx) or PDF file of up to 50 MB, then ask about it in the chat.</p>
      <AddFile
        onError={setError}
        onAdded={(file) =>
          setFiles((list) => [file, ...(list ?? []).filter((other) => other.id !== file.id)])
        }
      />
      {error && <p className="error" role="alert">{error}</p>}
      {files?.length === 0 && <p>There are no files yet.</p>}
      <ul>
        {files?.map((file) => (
          <li key={file.id}>
            <p><strong>{file.name}</strong></p>
            <p className="detail">
              <span>{size(file.size)}</span>
              {file.type === 'pdf' && <span>{file.pages} pages</span>}
              <span>Added {new Date(file.at).toLocaleDateString()}</span>
            </p>
            {file.notes?.map((note) => <p key={note} className="hint">{note}</p>)}
            {file.tables?.map((table) => (
              <details key={table.name}>
                <summary>
                  {table.sheet || 'Table'}: {table.rows.toLocaleString()} rows, {table.columns.length}{' '}
                  columns{table.notes.length > 0 && `, ${table.notes.length} note(s) to check`}
                </summary>
                {table.notes.map((note) => <p key={note} className="hint">{note}</p>)}
                <div className="table">
                  <table>
                    <thead>
                      <tr><th>Column</th><th>Type</th><th className="number">Missing</th><th>Values</th></tr>
                    </thead>
                    <tbody>
                      {table.columns.map((column) => (
                        <tr key={column.name}>
                          <td>{column.label}</td>
                          <td>{column.type === 'text' ? 'text' : column.type === 'date' || column.type === 'timestamp' ? 'date' : 'number'}</td>
                          <td className="number">{column.missing}</td>
                          <td>{column.detail}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </details>
            ))}
            <div className="actions">
              {deleting === file.id ? (
                <>
                  <button type="button" onClick={() => remove(file.id)}>Yes, delete for good</button>
                  <button type="button" onClick={() => setDeleting(null)}>Keep</button>
                </>
              ) : (
                <button type="button" onClick={() => setDeleting(file.id)}>Delete</button>
              )}
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}
