import { useCallback, useEffect, useState } from 'react'
import { disconnectGoogle, getConnections, startGoogle, type Connections } from '../../lib/api'
import FigmaSection from './FigmaSection'
import LaptopSection from './LaptopSection'
import McpSection from './McpSection'
import Privacy from './Privacy'

const message = (error: unknown) => (error instanceof Error ? error.message : 'Something went wrong.')

export default function ConnectionsPage({ onChange }: { onChange: () => void }) {
  const [all, setAll] = useState<Connections | null>(null)
  const google = all?.google
  const [signIn, setSignIn] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [asking, setAsking] = useState(false)

  const refresh = useCallback(
    () => getConnections().then(setAll).catch((e) => setError(message(e))),
    [],
  )
  const changed = useCallback(async () => {
    await refresh()
    onChange()
  }, [refresh, onChange])
  const fail = useCallback((e: unknown) => setError(e === null ? null : message(e)), [])

  useEffect(() => void refresh(), [refresh])

  // While the user signs in on Google's page, look for the result.
  useEffect(() => {
    if (!signIn) return
    const timer = setInterval(async () => {
      const result = await getConnections().catch(() => null)
      if (!result) return
      setAll(result)
      if (result.google.status === 'active' && !result.google.missing.length) setSignIn(null)
    }, 2000)
    return () => clearInterval(timer)
  }, [signIn])

  const connected = google?.status === 'active'
  useEffect(onChange, [connected, onChange])

  async function connect() {
    setError(null)
    setNotice(null)
    // Opened before waiting, or the browser would block it as a pop-up.
    const tab = window.open('', '_blank')
    try {
      const { url } = await startGoogle()
      if (tab) {
        tab.opener = null
        tab.location.href = url
      }
      setSignIn(url)
    } catch (problem) {
      tab?.close()
      setError(message(problem))
    }
  }

  async function disconnect() {
    setAsking(false)
    setError(null)
    try {
      const { revoked } = await disconnectGoogle()
      if (!revoked) {
        setNotice('A1 forgot the sign-in, but could not tell Google. Remove A1 at myaccount.google.com/permissions too.')
      }
      await refresh()
    } catch (problem) {
      setError(message(problem))
    }
  }

  return (
    <section className="memory" aria-label="Connections">
      {error && <p className="error" role="alert">{error}</p>}
      {all && <LaptopSection laptop={all.laptop} onChange={changed} onError={fail} />}
      <h2>Google: Gmail, Calendar and Drive</h2>
      {notice && <p role="status">{notice}</p>}
      {google && (
        <>
          <p role="status">
            {connected && <>Connected as <strong>{google.email}</strong></>}
            {google.status === 'expired' && 'The sign-in has ended. Connect again to continue.'}
            {google.status === 'none' && 'Not connected'}
          </p>
          {google.missing.length > 0 && (
            <p className="error">
              Not allowed yet: {google.missing.join(', ')}. Connect again and tick every box.
            </p>
          )}
          {!google.configured && (
            <p>
              First add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to backend/.env, then restart the
              backend. The steps are in README.md.
            </p>
          )}
          <ul className="plain">
            <li>A1 can read your email, calendar and Drive files.</li>
            <li>A1 always asks you on screen before it sends an email, invites people or deletes an event.</li>
            <li>A1 cannot delete email or change Drive files.</li>
            <li>What it reads to answer you goes to the AI service (Groq) and is saved with the chat in Supabase.</li>
          </ul>
          <div className="actions">
            <button type="button" className="primary" disabled={!google.configured} onClick={connect}>
              {google.status === 'none' ? 'Connect Google' : 'Connect again'}
            </button>
            {google.status !== 'none' && !asking && (
              <button type="button" onClick={() => setAsking(true)}>Disconnect</button>
            )}
            {asking && (
              <>
                <button type="button" onClick={disconnect}>Yes, disconnect</button>
                <button type="button" onClick={() => setAsking(false)}>Keep</button>
              </>
            )}
          </div>
          {signIn && (
            <p>
              Finish the sign-in on Google's page. If it did not open,{' '}
              <a href={signIn} target="_blank" rel="noopener noreferrer">open it here</a>.
            </p>
          )}
        </>
      )}
      {all && <FigmaSection figma={all.figma} onChange={changed} onError={fail} />}
      {all && <McpSection apps={all.mcp} onChange={changed} onError={fail} />}
      <Privacy />
    </section>
  )
}
