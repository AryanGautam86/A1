import { useEffect, useState } from 'react'
import { getUsage, switchAgent, type Health, type Usage } from '../../lib/api'

const ALWAYS_ON = ['orchestrator', 'memory']

type Props = { agents: Health['agents']; version: number; onChange: () => void }

export default function AgentList({ agents, version, onChange }: Props) {
  const [usage, setUsage] = useState<Usage | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    getUsage().then(setUsage).catch(() => setUsage(null))
  }, [version])

  async function change(name: string, on: boolean) {
    setError(null)
    try {
      await switchAgent(name, on)
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : 'This did not work.')
    }
    onChange()
  }

  return (
    <>
      {usage && (
        <p>
          <strong>AI used today:</strong> {usage.calls.toLocaleString()} of{' '}
          {usage.max_calls.toLocaleString()} calls, {usage.tokens.toLocaleString()} tokens
          {usage.usd > 0 && `, $${usage.usd.toFixed(2)} of $${usage.max_usd.toFixed(2)}`}
        </p>
      )}
      <h2>Agents</h2>
      {error && <p className="error" role="alert">{error}</p>}
      <ul>
        {agents.map((agent) => (
          <li key={agent.name} title={agent.description}>
            <span className="name">{agent.name.replaceAll('_', ' ')}</span>
            {!agent.built ? (
              <span>Not built yet</span>
            ) : ALWAYS_ON.includes(agent.name) ? (
              <span>Always on</span>
            ) : (
              <label>
                {!agent.enabled ? 'Off' : agent.connected ? 'On' : 'Not connected'}{' '}
                <input
                  type="checkbox"
                  checked={agent.enabled}
                  aria-label={`${agent.name.replaceAll('_', ' ')} agent`}
                  onChange={(event) => void change(agent.name, event.target.checked)}
                />
              </label>
            )}
          </li>
        ))}
      </ul>
    </>
  )
}
