import { useState } from 'react'
import { switchApp, type AppConnection } from '../../lib/api'

type Props = { apps: AppConnection[]; onChange: () => Promise<void>; onError: (error: unknown) => void }

export default function McpSection({ apps, onChange, onError }: Props) {
  const [busy, setBusy] = useState<string | null>(null)

  async function change(app: AppConnection) {
    setBusy(app.id)
    onError(null)
    try {
      await switchApp(app.id, !app.on)
      await onChange()
    } catch (error) {
      onError(error)
    }
    setBusy(null)
  }

  return (
    <section aria-label="More apps">
      <h2>More apps (MCP)</h2>
      <p className="hint">Free, with no account. When one is on, your question about it is sent to that service.</p>
      <ul>
        {apps.map((app) => (
          <li key={app.id} className="app">
            <div>
              <strong>{app.title}</strong>
              <div className="detail">{app.about} ({app.host})</div>
              {app.on && !app.ready && <div className="error">Not answering yet. A1 keeps trying.</div>}
            </div>
            <button
              type="button"
              aria-pressed={app.on}
              aria-label={`${app.title}: turn ${app.on ? 'off' : 'on'}`}
              disabled={busy !== null}
              onClick={() => void change(app)}
            >
              {busy === app.id ? 'Wait…' : app.on ? 'Turn off' : 'Turn on'}
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}
