import { useState, type FormEvent } from 'react'
import { connectFigma, disconnectFigma, type FigmaConnection } from '../../lib/api'

type Props = { figma: FigmaConnection; onChange: () => Promise<void>; onError: (error: unknown) => void }

export default function FigmaSection({ figma, onChange, onError }: Props) {
  const [token, setToken] = useState('')
  const [busy, setBusy] = useState(false)
  const connected = figma.status === 'active'

  async function run(work: () => Promise<void>) {
    setBusy(true)
    onError(null)
    try {
      await work()
      await onChange()
    } catch (error) {
      onError(error)
    }
    setBusy(false)
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    const value = token.trim()
    setToken('')
    if (value) void run(() => connectFigma(value))
  }

  return (
    <section aria-label="Figma">
      <h2>Figma</h2>
      <p role="status">
        {connected && <>Connected as <strong>{figma.name}</strong></>}
        {figma.status === 'expired' && 'The token has ended. Add a new one.'}
        {figma.status === 'none' && 'Not connected'}
      </p>
      {connected ? (
        <button type="button" disabled={busy} onClick={() => void run(disconnectFigma)}>
          Disconnect Figma
        </button>
      ) : (
        <>
          <ol className="plain">
            <li>In Figma, open your account menu, then Settings, then Security.</li>
            <li>Under Personal access tokens, choose Generate new token.</li>
            <li>
              Allow: current_user:read, file_content:read, file_metadata:read, file_comments:read and
              file_comments:write.
            </li>
            <li>Copy the token and paste it here. It is stored encrypted.</li>
          </ol>
          <form onSubmit={submit}>
            <input
              type="password"
              aria-label="Figma token"
              placeholder="figd_…"
              autoComplete="off"
              value={token}
              onChange={(event) => setToken(event.target.value)}
            />
            <button type="submit" className="primary" disabled={busy || !token.trim()}>
              {busy ? 'Checking…' : 'Connect Figma'}
            </button>
          </form>
        </>
      )}
      <p className="hint">
        A1 can read designs and write comments. It asks you before it posts. It cannot change a design.
        Free Figma accounts can read only a few files each month, so A1 keeps a copy on this computer.
      </p>
    </section>
  )
}
