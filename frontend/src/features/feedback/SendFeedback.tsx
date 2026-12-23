import { useEffect, useRef, useState, type FormEvent } from 'react'

const KINDS = [['bug', 'Bug'], ['idea', 'Idea'], ['other', 'Something else']] as const
type Kind = (typeof KINDS)[number][0]

/** “Send feedback” from the account menu: a bug, an idea, and how much the person likes A1. */
export default function SendFeedback({ onClose }: { onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [kind, setKind] = useState<Kind>('idea')
  const [stars, setStars] = useState<number | null>(null)
  const [message, setMessage] = useState('')
  const [state, setState] = useState<'idle' | 'sending' | 'sent' | 'failed'>('idle')

  useEffect(() => {
    if (!dialog.current?.open) dialog.current?.showModal()
  }, [])

  async function send(event: FormEvent) {
    event.preventDefault()
    setState('sending')
    const page = location.hash.replace(/^#\/?/, '').split('/')[0] || 'home'
    const response = await fetch('/api/feedback/app', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ kind, stars, message, page: /^[a-z0-9_-]{1,30}$/.test(page) ? page : null }),
    }).catch(() => null)
    setState(response?.ok ? 'sent' : 'failed')
  }

  return (
    <dialog
      ref={dialog} className="send-feedback" aria-label="Send feedback" onClose={onClose}
      onClick={(event) => event.target === dialog.current && onClose()}
    >
      <header>
        <h2>Send feedback</h2>
        <button type="button" className="close" aria-label="Close" onClick={onClose}>✕</button>
      </header>
      {state === 'sent' ? (
        <div className="sent">
          <p>Thank you! Your feedback was sent.</p>
          <button type="button" className="primary" onClick={onClose}>Done</button>
        </div>
      ) : (
        <form onSubmit={send}>
          <div className="kinds" role="radiogroup" aria-label="What is it about?">
            {KINDS.map(([key, text]) => (
              <button key={key} type="button" role="radio" aria-checked={kind === key} onClick={() => setKind(key)}>
                {text}
              </button>
            ))}
          </div>
          <label>
            {kind === 'bug' ? 'What went wrong, and what did you do just before?' : kind === 'idea' ? 'What would make A1 better?' : 'Your message'}
            <textarea
              required autoFocus rows={5} maxLength={2000} value={message}
              onChange={(event) => setMessage(event.target.value)}
            />
          </label>
          <div className="stars-row">
            <span>How much do you like A1? (optional)</span>
            <div className="stars" role="radiogroup" aria-label="Stars">
              {[1, 2, 3, 4, 5].map((n) => (
                <button
                  key={n} type="button" role="radio" aria-checked={stars === n} aria-label={`${n} star${n > 1 ? 's' : ''}`}
                  className={stars !== null && n <= stars ? 'on' : ''} onClick={() => setStars(stars === n ? null : n)}
                >
                  ★
                </button>
              ))}
            </div>
          </div>
          {state === 'failed' && <p className="error" role="alert">It could not be sent. Please try again.</p>}
          <div className="feedback-actions">
            <button type="submit" className="primary" disabled={state === 'sending' || !message.trim()} data-track={`send-feedback:${kind}`}>
              {state === 'sending' ? 'Sending…' : 'Send'}
            </button>
            <button type="button" onClick={onClose}>Cancel</button>
          </div>
          <p className="hint">Only what you write here is sent, not your chats.</p>
        </form>
      )}
    </dialog>
  )
}
