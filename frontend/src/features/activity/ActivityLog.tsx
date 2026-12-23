import { useEffect, useState } from 'react'
import { getActivity, type Activity } from '../../lib/api'

const ACTION_TEXT: Record<string, string> = {
  approval_requested: 'Asked for approval',
  approved: 'You approved',
  rejected: 'Not approved',
  edited: 'You edited',
  started: 'Started',
  executed: 'Done',
  failed: 'Failed',
  unknown: 'Result unknown',
  blocked: 'Blocked',
  expired: 'Expired',
  forgotten: 'Deleted',
}

export default function ActivityLog({ version }: { version: number }) {
  const [entries, setEntries] = useState<Activity[] | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    // Wait a moment, because several updates usually arrive together.
    const timer = setTimeout(() => {
      getActivity(controller.signal)
        .then((list) => {
          setEntries(list)
          setFailed(false)
        })
        .catch(() => {
          if (!controller.signal.aborted) setFailed(true)
        })
    }, 300)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [version])

  return (
    <section>
      <h2>Activity</h2>
      {failed && <p role="alert">Could not load the activity log.</p>}
      {entries?.length === 0 && <p>Nothing yet.</p>}
      <ul>
        {entries?.map((entry) => (
          <li key={entry.id}>
            <span>
              {ACTION_TEXT[entry.action] ?? entry.action}
              {entry.via === 'voice' && ' by voice'}: {entry.tool?.replaceAll('_', ' ')}
            </span>
            <time dateTime={entry.at}>
              {new Date(entry.at).toLocaleString([], {
                day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit',
              })}
            </time>
          </li>
        ))}
      </ul>
    </section>
  )
}
