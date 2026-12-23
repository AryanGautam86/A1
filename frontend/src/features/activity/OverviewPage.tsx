import { useCallback, useEffect, useState } from 'react'
import { getHealth, type Health } from '../../lib/api'
import ActivityLog from './ActivityLog'
import AgentList from './AgentList'

const DATABASE_TEXT: Record<Health['database'], string> = {
  ready: 'Ready',
  needs_migration: 'Connected. Create the tables next: python -m app.db.migrate',
  not_connected: 'Not connected. Check DATABASE_URL in backend/.env',
  error: 'Error. See the backend terminal',
}

export default function OverviewPage({ version }: { version: number }) {
  const [health, setHealth] = useState<Health | null>(null)
  const [failed, setFailed] = useState(false)

  const load = useCallback(() => {
    getHealth()
      .then((result) => {
        setHealth(result)
        setFailed(false)
      })
      .catch(() => setFailed(true))
  }, [])
  useEffect(load, [load])

  return (
    <section className="memory overview" aria-label="Agents and activity">
      {failed && <p role="alert">A1 is not running. Double-click Start A1 in the A1 folder, then open this page again.</p>}
      {health && (
        <>
          <p><strong>Database:</strong> {DATABASE_TEXT[health.database]}</p>
          <p>
            <strong>AI:</strong>{' '}
            {health.ai === 'ready' ? 'Ready' : 'Not connected. Check GROQ_API_KEY in backend/.env'}
          </p>
          <AgentList agents={health.agents} version={version} onChange={load} />
          <ActivityLog version={version} />
        </>
      )}
    </section>
  )
}
