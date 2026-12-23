import { useState, type FormEvent } from 'react'
import { DotsIcon } from '../../Icons'
import type { ChatTitle } from '../../lib/api'
import Popup from '../../Popup'

type Props = {
  chat: ChatTitle
  current: boolean
  onOpen: () => void
  onRename: (title: string) => Promise<void>
  onDelete: () => Promise<void>
}

/** One chat in the sidebar, with its own small menu. */
export default function ChatRow({ chat, current, onOpen, onRename, onDelete }: Props) {
  const [title, setTitle] = useState<string | null>(null) // null: not renaming
  const [asking, setAsking] = useState(false)
  const [busy, setBusy] = useState(false)

  async function save(event: FormEvent) {
    event.preventDefault()
    const next = title?.trim()
    if (!next || busy) return
    setBusy(true)
    if (next !== chat.title) await onRename(next)
    setBusy(false)
    setTitle(null)
  }

  if (title !== null) {
    return (
      <form className="rename" onSubmit={save}>
        <input
          autoFocus aria-label="New title" value={title} maxLength={80}
          onFocus={(event) => event.target.select()}
          onChange={(event) => setTitle(event.target.value)}
          onKeyDown={(event) => event.key === 'Escape' && setTitle(null)}
        />
        <button type="submit" disabled={!title.trim() || busy}>Save</button>
        <button type="button" onClick={() => setTitle(null)}>Cancel</button>
      </form>
    )
  }

  return (
    <div className="chat-row">
      <button
        type="button" className="side-item" title={chat.title}
        aria-current={current ? 'page' : undefined} onClick={onOpen}
      >
        <span>{chat.title}</span>
      </button>
      <Popup label={`Options for ${chat.title}`} className="row-menu" floating button={<DotsIcon />} onClose={() => setAsking(false)}>
        {(close) => asking ? (
          <>
            <p>Delete this chat for good? What A1 remembered stays on the Memory page.</p>
            <button
              type="button" className="danger" disabled={busy}
              onClick={async () => {
                setBusy(true)
                await onDelete()
                setBusy(false)
                close()
              }}
            >
              Yes, delete
            </button>
            <button type="button" onClick={close}>Keep</button>
          </>
        ) : (
          <>
            <button
              type="button"
              onClick={() => {
                close()
                setTitle(chat.title)
              }}
            >
              Rename
            </button>
            <button type="button" className="danger" onClick={() => setAsking(true)}>Delete</button>
          </>
        )}
      </Popup>
    </div>
  )
}
