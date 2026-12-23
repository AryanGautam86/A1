import { useState } from 'react'

const REASONS = [
  ['wrong', 'Wrong answer'],
  ['slow', 'Too slow'],
  ['no_action', "Didn't do the action"],
  ['misheard', 'Misheard me'],
  ['other', 'Other'],
] as const
type Reason = (typeof REASONS)[number][0]

type Props = {
  conversationId: string
  fromEnd: number // 0: the latest answer of the chat
}

/** 👍 / 👎 under one of A1's answers. A 👎 can say what went wrong. */
export default function Feedback({ conversationId, fromEnd }: Props) {
  const [rating, setRating] = useState<1 | -1 | null>(null)
  const [asking, setAsking] = useState(false)
  const [reason, setReason] = useState<Reason | null>(null)
  const [comment, setComment] = useState('')
  const [share, setShare] = useState(false)
  const [state, setState] = useState<'idle' | 'sending' | 'thanks' | 'failed'>('idle')

  async function send(value: 1 | -1, details = false) {
    setState('sending')
    const response = await fetch('/api/feedback', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        conversation_id: conversationId, from_end: fromEnd, rating: value,
        ...(details ? { reason, comment, share } : {}),
      }),
    }).catch(() => null)
    setState(response?.ok ? 'thanks' : 'failed')
    if (response?.ok && details) setAsking(false)
  }

  function rate(value: 1 | -1) {
    setRating(value)
    if (value === 1) {
      setAsking(false)
      void send(1)
    } else {
      setAsking(true)
      void send(-1) // counted at once; the details follow if the person adds them
    }
  }

  return (
    <div className="feedback">
      <div className="thumbs" role="group" aria-label="Was this answer good?">
        <button type="button" aria-label="Good answer" aria-pressed={rating === 1} data-track="feedback:up" onClick={() => rate(1)}>
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 10v11H3V10zM7 10l4-7a2 2 0 0 1 3 2l-1 5h6a2 2 0 0 1 2 2.3l-1.4 7A2 2 0 0 1 17.6 21H7" /></svg>
        </button>
        <button type="button" aria-label="Bad answer" aria-pressed={rating === -1} data-track="feedback:down" onClick={() => rate(-1)}>
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M17 14V3h4v11zM17 14l-4 7a2 2 0 0 1-3-2l1-5H5a2 2 0 0 1-2-2.3l1.4-7A2 2 0 0 1 6.4 3H17" /></svg>
        </button>
        {state === 'thanks' && !asking && <span className="thanks">Thanks for the feedback</span>}
        {state === 'failed' && <span className="thanks">Could not send. Try again.</span>}
      </div>
      {asking && (
        <form
          className="feedback-form"
          onSubmit={(event) => {
            event.preventDefault()
            void send(-1, true)
          }}
        >
          <p>What went wrong?</p>
          <div className="reasons">
            {REASONS.map(([key, text]) => (
              <button key={key} type="button" aria-pressed={reason === key} onClick={() => setReason(reason === key ? null : key)}>
                {text}
              </button>
            ))}
          </div>
          <textarea
            rows={2} maxLength={1000} placeholder="Tell us more (optional)" aria-label="More about what went wrong"
            value={comment} onChange={(event) => setComment(event.target.value)}
          />
          <label className="share">
            <input type="checkbox" checked={share} onChange={(event) => setShare(event.target.checked)} />
            Include this question and answer, so the team can see what went wrong
          </label>
          <div className="feedback-actions">
            <button type="submit" className="primary" disabled={state === 'sending'}>Send</button>
            <button type="button" onClick={() => setAsking(false)}>Close</button>
          </div>
        </form>
      )}
    </div>
  )
}
