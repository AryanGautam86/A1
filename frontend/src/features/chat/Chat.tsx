import { useCallback, useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from 'react'
import { MicIcon, SendIcon, StopIcon, VoiceIcon } from '../../Icons'
import Card from '../../cards/Card'
import Feedback from '../feedback/Feedback'
import { tidyNumbers } from '../../lib/text'
import ToolItem from '../approvals/ToolItem'
import AddFile from '../files/AddFile'
import { speaker } from '../voice/speaker'
import { useRecorder } from '../voice/useRecorder'
import type { useChat } from './useChat'

// Put in the message box with one click, to edit or send.
const STARTERS = [
  'Play Kesariya on YouTube',
  'What is the latest news about ISRO?',
  'Set a timer for 10 minutes',
  'Find a café near me',
]

type Props = {
  chat: ReturnType<typeof useChat>
  name: string
  onVoiceMode: () => void
  /** Another greeting and other ideas, as on the Agentic RAG page. */
  greeting?: ReactNode
  starters?: string[]
}

/** Shows **bold** and *italic* words of an answer. A lone star, as in 3 * 4, stays. */
function formatted(text: string) {
  return tidyNumbers(text)
    .split(/(\*\*[^\n]+?\*\*|(?<![\w*])\*[^\s*](?:[^*\n]*[^\s*])?\*(?![\w*]))/g)
    .map((part, i) =>
      i % 2 === 0 ? part
      : part.startsWith('**') ? <strong key={i}>{part.slice(2, -2)}</strong>
      : <em key={i}>{part.slice(1, -1)}</em>,
    )
}

/** Normal mode: type or speak, and read the answers. */
export default function Chat({ chat, name, onVoiceMode, greeting, starters = STARTERS }: Props) {
  const [talking, setTalking] = useState(false)
  const [draft, setDraft] = useState('')
  const [queued, setQueued] = useState(false)
  const { send, setError, setNotice, stop } = chat
  const bottom = useRef<HTMLDivElement>(null)
  const box = useRef<HTMLTextAreaElement>(null)

  // Spoken words go into the box, so you can correct them before sending.
  const onSpeech = useCallback((text: string) => {
    setDraft((now) => (now.trim() ? `${now.trimEnd()} ${text}` : text))
    box.current?.focus()
  }, [])
  const recorder = useRecorder(onSpeech, setError)

  useEffect(() => {
    speaker.listen((text) => setTalking(text !== null))
    return () => speaker.listen(null)
  }, [])

  useEffect(() => {
    bottom.current?.scrollIntoView({ block: 'end' })
  }, [chat.items, chat.working])

  const text = draft.trim()
  const canSend = text !== '' && recorder.state === 'idle'

  function submit() {
    if (!canSend) return
    if (!chat.connected) setQueued(true)
    else if (send(text, 'text')) setDraft('')
  }

  // Enter was pressed while A1 was still connecting.
  useEffect(() => {
    if (!queued || !chat.connected) return
    const timer = setTimeout(() => {
      setQueued(false)
      if (text && send(text, 'text')) setDraft('')
    })
    return () => clearTimeout(timer)
  }, [queued, chat.connected, text, send])

  function onKey(event: KeyboardEvent) {
    if (event.key !== 'Enter' || event.shiftKey || event.nativeEvent.isComposing) return
    event.preventDefault()
    submit()
  }

  function toggleMic() {
    if (recorder.state === 'recording') {
      recorder.stop()
      return
    }
    // A1's own voice must not end up in the recording.
    speaker.stop()
    setError(null)
    void recorder.start()
  }

  const last = chat.items.at(-1)
  const waiting = chat.items.some((item) => item.kind === 'tool' && item.status === 'pending')
  const placeholder = {
    idle: 'Ask A1 anything',
    recording: 'Listening… press the mic again when you finish',
    transcribing: 'Writing down what you said…',
  }[recorder.state]

  // For 👍 / 👎: how many of A1's answers come after each one (0 for the latest).
  const answersAfter: number[] = []
  let lastAnswer = -1
  for (let i = chat.items.length - 1, after = 0; i >= 0; i--) {
    const entry = chat.items[i]
    if (entry.kind === 'message' && entry.role === 'assistant') {
      if (lastAnswer < 0) lastAnswer = i
      answersAfter[i] = after++
    }
  }

  return (
    <section className={chat.items.length ? 'chat' : 'chat fresh'} aria-label="Chat">
      <div className="messages" role="log" aria-live="polite">
        {chat.items.length === 0 && (
          <p className="empty">{greeting ?? <>What can I help you with, <span className="name">{name}</span>?</>}</p>
        )}
        {chat.items.map((item, index) =>
          item.kind === 'tool' ? (
            <ToolItem
              key={`${item.id} ${item.approval_id} ${item.status}`}
              card={item}
              busy={chat.working}
              onDecide={chat.decide}
            />
          ) : item.kind === 'artifact' ? (
            <Card key={item.id} card={item} />
          ) : (
            <div key={index} className={`turn ${item.role}`}>
              <p className={`message ${item.role}`}>{formatted(item.text)}</p>
              {item.role === 'assistant' && chat.conversationId && !(chat.working && index === lastAnswer) && (
                <Feedback
                  key={`${chat.conversationId} ${answersAfter[index]}`}
                  conversationId={chat.conversationId} fromEnd={answersAfter[index]}
                />
              )}
            </div>
          ),
        )}
        {chat.working && !(last?.kind === 'message' && last.role === 'assistant') && (
          <p className="message assistant">Thinking…</p>
        )}
        <div ref={bottom} />
      </div>

      {!chat.connected && (
        <p className="notice" role="status">
          {queued ? 'Connecting… your message goes out in a moment' : 'Connecting…'}
        </p>
      )}
      {chat.notice && <p className="notice" role="status">{chat.notice}</p>}
      {chat.error && <p className="error" role="alert">{chat.error}</p>}

      <form
        className="composer"
        onSubmit={(event) => {
          event.preventDefault()
          submit()
        }}
      >
        <AddFile
          icon
          onError={setError}
          onAdded={(file) => setNotice(`${file.name} is ready. Ask a question about it.`)}
        />
        <textarea
          ref={box}
          rows={1}
          aria-label="Message"
          placeholder={placeholder}
          value={draft}
          maxLength={8000}
          onChange={(event) => {
            setDraft(event.target.value)
            setQueued(false)
          }}
          onKeyDown={onKey}
        />
        <button
          type="button"
          className={`round ${recorder.state}`}
          data-track="chat:microphone"
          aria-label={recorder.state === 'recording' ? 'Finish speaking' : 'Speak'}
          title={recorder.state === 'recording' ? 'Finish speaking' : 'Speak'}
          aria-pressed={recorder.state === 'recording'}
          disabled={recorder.state === 'transcribing'}
          onClick={toggleMic}
        >
          <MicIcon />
        </button>
        {(chat.working || talking || waiting) && !text ? (
          <button type="button" className="round send" aria-label="Stop" title="Stop" data-track="chat:stop" onClick={stop}>
            <StopIcon />
          </button>
        ) : !text && recorder.state === 'idle' ? (
          <button type="button" className="round send" aria-label="Voice mode" title="Voice mode" data-track="chat:voice-mode" onClick={onVoiceMode}>
            <VoiceIcon />
          </button>
        ) : (
          <button type="submit" className="round send" aria-label="Send" title="Send" data-track="chat:send" disabled={!canSend}>
            <SendIcon />
          </button>
        )}
      </form>
      {chat.items.length === 0 && !draft && (
        <ul className="starters" aria-label="Ideas to start with">
          {starters.map((starter) => (
            <li key={starter}>
              <button
                type="button"
                data-track="chat:idea-chip"
                onClick={() => {
                  setDraft(starter)
                  box.current?.focus()
                }}
              >
                {starter}
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
