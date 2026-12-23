import { useEffect, useState } from 'react'
import type { ToolCard, ToolStatus } from '../../lib/api'

const STATUS_TEXT: Record<ToolStatus, string> = {
  pending: 'Waiting for your approval',
  executing: 'Working…',
  executed: 'Done',
  failed: 'Not done',
  unknown: 'Not sure if this finished. Please check before trying again',
  rejected: 'Not approved, so not done',
  expired: 'Expired, so not done',
  blocked: 'Blocked by A1’s safety rules',
}

type Props = {
  card: ToolCard
  busy: boolean
  byVoice?: boolean // in voice mode, where less risky actions can also be approved aloud
  onDecide: (
    card: ToolCard,
    decision: 'approve' | 'reject' | 'edit',
    input?: Record<string, string>,
  ) => void
}

export default function ToolItem({ card, busy, byVoice, onDecide }: Props) {
  const name =
    card.preview?.title ??
    (card.asked_agent ? `${card.asked_agent} agent` : card.tool).replaceAll('_', ' ')
  const [expired, setExpired] = useState(false)
  const [draft, setDraft] = useState<Record<string, string> | null>(null)

  useEffect(() => {
    if (card.status !== 'pending' || !card.expires_at) return
    const left = new Date(card.expires_at).getTime() - Date.now()
    const timer = setTimeout(() => setExpired(true), Math.max(0, left))
    return () => clearTimeout(timer)
  }, [card.status, card.expires_at])

  const status: ToolStatus = card.status === 'pending' && expired ? 'expired' : card.status

  if (!card.preview) {
    return (
      <p className="tool-line" title={card.error ?? undefined}>
        {name}: {STATUS_TEXT[status]}
        {card.error && ` (${card.error.split('\n')[0].slice(0, 90)})`}
      </p>
    )
  }

  return (
    <section className={`approval ${status}`} aria-label={name}>
      <h3>{name}</h3>
      <dl>
        {card.preview.fields.filter((f) => !f.hidden && (draft || f.value)).map((field) => (
          <div key={field.key}>
            <dt>{field.label}</dt>
            <dd>
              {draft && !field.fixed ? (
                <textarea
                  aria-label={field.label}
                  value={draft[field.key]}
                  onChange={(event) => setDraft({ ...draft, [field.key]: event.target.value })}
                />
              ) : (
                field.value
              )}
            </dd>
          </div>
        ))}
      </dl>
      <p className="status">
        {STATUS_TEXT[status]}
        {card.error && `. ${card.error}`}
      </p>
      {status === 'pending' && card.expires_at && (
        <>
          <p className="hint">
            {!byVoice ? 'Use the buttons to decide.'
              : card.tool === 'send_whatsapp' ? 'Use the buttons, or say “A1, approve” or “A1, reject”.'
              : card.risk < 3 ? 'Use the buttons, or say “A1, yes” or “A1, no”.'
              : 'Use the buttons to decide.'}{' '}
            Expires at{' '}
            {new Date(card.expires_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}.
          </p>
          {draft ? (
            <div className="actions">
              <button type="button" disabled={busy} onClick={() => onDecide(card, 'edit', draft)}>
                Save changes
              </button>
              <button type="button" onClick={() => setDraft(null)}>Cancel</button>
            </div>
          ) : (
            <div className="actions">
              <button
                type="button"
                className="primary"
                data-track="approval:approve"
                disabled={busy}
                onClick={() => onDecide(card, 'approve')}
              >
                Approve
              </button>
              <button
                type="button"
                data-track="approval:edit"
                disabled={busy}
                onClick={() =>
                  setDraft(Object.fromEntries(card.preview!.fields.filter((f) => !f.fixed).map((f) => [f.key, f.value])))
                }
              >
                Edit
              </button>
              <button type="button" data-track="approval:reject" disabled={busy} onClick={() => onDecide(card, 'reject')}>
                Reject
              </button>
            </div>
          )}
        </>
      )}
    </section>
  )
}
