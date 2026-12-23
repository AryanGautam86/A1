import { useRef, useState } from 'react'
import { PlusIcon } from '../../Icons'
import { uploadFile, type DataFile } from '../../lib/api'

type Props = { onAdded: (file: DataFile) => void; onError: (message: string | null) => void; icon?: boolean }

export default function AddFile({ onAdded, onError, icon }: Props) {
  const input = useRef<HTMLInputElement>(null)
  const [reading, setReading] = useState(false)

  async function add(file: File) {
    onError(null)
    setReading(true)
    try {
      onAdded(await uploadFile(file))
    } catch (error) {
      onError(error instanceof Error ? error.message : 'The file could not be added.')
    } finally {
      setReading(false)
    }
  }

  return (
    <>
      <button
        type="button"
        className={icon ? `round ${reading ? 'transcribing' : ''}` : undefined}
        aria-label={icon ? 'Add file' : undefined}
        title={icon ? (reading ? 'Reading the file…' : 'Add file') : undefined}
        disabled={reading}
        onClick={() => input.current?.click()}
      >
        {icon ? <PlusIcon /> : reading ? 'Reading the file…' : 'Add file'}
      </button>
      <input
        ref={input}
        type="file"
        hidden
        aria-label="File"
        accept=".csv,.tsv,.xlsx,.pdf"
        onChange={(event) => {
          const file = event.target.files?.[0]
          event.target.value = ''
          if (file) void add(file)
        }}
      />
    </>
  )
}
