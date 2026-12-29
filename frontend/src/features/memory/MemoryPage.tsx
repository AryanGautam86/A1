import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { deleteMemory, editMemory, getMemories, getMemoryCount, type Memory } from '../../lib/api'

function Row({ memory, onChanged }: { memory: Memory; onChanged: () => Promise<void> }) {
  const [mode, setMode] = useState<'view' | 'edit' | 'delete'>('view')
  const [text, setText] = useState(memory.content)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function run(action: () => Promise<void>) {
    setBusy(true)
    setError(null)
    try {
      await action()
      setMode('view')
      await onChanged()
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : 'That did not work.')
    } finally {
      setBusy(false)
    }
  }

  function save(event: FormEvent) {
    event.preventDefault()
    void run(() => editMemory(memory.id, text))
  }

  return (
    <li>
      {mode === 'edit' ? (
        <form onSubmit={save}>
          <input
            aria-label="Memory"
            value={text}
            minLength={3}
            maxLength={300}
            required
            onChange={(event) => setText(event.target.value)}
          />
          <button type="submit" disabled={busy}>Save</button>
          <button type="button" onClick={() => setMode('view')}>Cancel</button>
        </form>
      ) : (
        <>
          <p>{memory.content}</p>
          <p className="detail">
            {memory.kind}, saved {new Date(memory.at).toLocaleDateString()}
            {memory.expires_at && `, until ${new Date(memory.expires_at).toLocaleDateString()}`}
          </p>
          {mode === 'delete' ? (
            <div className="actions">
              <button type="button" disabled={busy} onClick={() => void run(() => deleteMemory(memory.id))}>
                Yes, delete for good
              </button>
              <button type="button" onClick={() => setMode('view')}>Keep</button>
            </div>
          ) : (
            <div className="actions">
              <button
                type="button"
                onClick={() => {
                  setText(memory.content)
                  setMode('edit')
                }}
              >
                Edit
              </button>
              <button type="button" onClick={() => setMode('delete')}>Delete</button>
            </div>
          )}
        </>
      )}
      {error && <p className="error" role="alert">{error}</p>}
    </li>
  )
}

export default function MemoryPage() {
  const [memories, setMemories] = useState<Memory[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [fill, setFill] = useState<{ count: number; room: number } | null>(null)

  const load = useCallback(async () => {
    try {
      const [found, counted] = await Promise.all([getMemories(), getMemoryCount()])
      setMemories(found)
      setFill(counted)
      setError(null)
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : 'Could not load your memories.')
    }
  }, [])

  useEffect(() => {
    void (async () => load())()
  }, [load])

  return (
    <section className="memory" aria-label="Memory">
      <h2>What A1 remembers</h2>
      <p>
        A1 saves lasting facts from what you say, usually a minute or two after a chat goes quiet. It
        saves nothing from a private chat. Deleting a memory does not delete the old chat it came
        from.
      </p>
      {fill && (
        <div className="memory-fill">
          <div className="memory-fill-text">
            <strong>{fill.count} of {fill.room} memories</strong>
            <span>{Math.min(100, Math.round((fill.count / fill.room) * 100))}% full</span>
          </div>
          <div
            className="memory-fill-bar" role="meter" aria-label="How full your memory is"
            aria-valuemin={0} aria-valuemax={fill.room} aria-valuenow={fill.count}
          >
            <span style={{ width: `${Math.min(100, (fill.count / fill.room) * 100)}%` }} />
          </div>
          <small>Once a week, A1 joins memories that say the same thing.</small>
        </div>
      )}
      <button type="button" onClick={() => void load()}>Refresh</button>
      {error && <p className="error" role="alert">{error}</p>}
      {memories?.length === 0 && (
        <p>Nothing yet. Try telling A1: “Remember that I like quiet cafes.”</p>
      )}
      <ul>
        {memories?.map((memory) => (
          <Row key={`${memory.id} ${memory.content}`} memory={memory} onChanged={load} />
        ))}
      </ul>
    </section>
  )
}
