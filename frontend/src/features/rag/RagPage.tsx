import { useEffect, useRef, useState } from 'react'
import { getChats, getFiles, type ChatTitle, type DataFile } from '../../lib/api'
import { go, replace } from '../../lib/route'
import Chat from '../chat/Chat'
import { useChat } from '../chat/useChat'
import AddFile from '../files/AddFile'

const message = (error: unknown) => (error instanceof Error ? error.message : 'Something went wrong.')

const STARTERS = [
  'Summarise my latest file',
  'What are the key numbers in my files?',
  'What is new in AI this week?',
  'Compare two sources on climate change',
]

type Props = {
  name: string
  muted: boolean
  chatId?: string
  routeKey: string
  onVoiceMode: () => void
  onActivity: () => void
}

/** Agentic RAG: its own chats, apart from Normal mode. An agent searches your files or the web,
 * step by step, and answers with the source of each fact. */
export default function RagPage({ name, muted, chatId, routeKey, onVoiceMode, onActivity }: Props) {
  const [files, setFiles] = useState<DataFile[] | null>(null)
  const [chats, setChats] = useState<ChatTitle[]>([])
  const [error, setError] = useState<string | null>(null)
  const [where, setWhere] = useState('') // '' = all my files, or 'web', or a file's name
  const scope = !files?.length || where === 'web' ? 'web' : where ? `file:${where}` : 'files'

  // A chat that began on this page keeps answering when it gets its own address.
  const started = useRef<string | null>(null)
  const chat = useChat({
    muted, voiceMode: false, onActivity, rag: scope,
    onStarted: (id) => {
      started.current = id
      replace(`#/rag/${id}`, routeKey)
    },
  })
  const { openChat, newChat, conversationId, working } = chat

  useEffect(() => {
    if (!chatId) newChat(false)
    else if (chatId !== started.current) openChat(chatId)
    started.current = null
  }, [chatId, routeKey, openChat, newChat])

  useEffect(() => {
    getFiles().then(setFiles).catch((problem) => setError(message(problem)))
  }, [])
  // The list of RAG chats is read again after each answer.
  useEffect(() => {
    if (!working) getChats('rag').then(setChats).catch(() => {})
  }, [working, conversationId])

  return (
    <section className="rag" aria-label="Agentic RAG">
      <aside className="rag-side">
        <button type="button" className="rag-new" data-track="rag:new-chat" onClick={() => go('#/rag')}>+ New RAG chat</button>
        <h2>RAG chats</h2>
        {chats.length === 0 && <p className="hint">No RAG chats yet.</p>}
        <ul className="rag-chats">
          {chats.map((entry) => (
            <li key={entry.id}>
              <button
                type="button" aria-current={entry.id === conversationId ? 'page' : undefined} data-track="rag:open-chat"
                onClick={() => go(`#/rag/${entry.id}`)}
              >
                {entry.title}
              </button>
            </li>
          ))}
        </ul>
        <h2>Your documents</h2>
        <AddFile
          onError={setError}
          onAdded={(added) => setFiles((list) => [added, ...(list ?? []).filter((other) => other.id !== added.id)])}
        />
        {error && <p className="error" role="alert">{error}</p>}
        {files?.length === 0 && <p className="hint">No files yet. The agent searches the web.</p>}
        <ul className="rag-files">
          {files?.map((entry) => (
            <li key={entry.id}>
              <strong>{entry.name}</strong>
              <span>{entry.type === 'pdf' ? `${entry.pages} pages` : 'Table'}</span>
            </li>
          ))}
        </ul>
      </aside>

      <div className="rag-chat">
        <div className="rag-bar">
          <span className="rag-tag">Agentic RAG</span>
          <label>
            Search in
            <select value={scope === 'web' ? 'web' : where} onChange={(event) => setWhere(event.target.value)}>
              {files?.length ? <option value="">All my files</option> : null}
              {files?.map((entry) => <option key={entry.id} value={entry.name}>{entry.name}</option>)}
              <option value="web">The web</option>
            </select>
          </label>
        </div>
        <Chat
          chat={chat} name={name} onVoiceMode={onVoiceMode} starters={STARTERS}
          greeting={<>Ask your <span className="name">documents</span> or the <span className="name">web</span></>}
        />
      </div>
    </section>
  )
}
