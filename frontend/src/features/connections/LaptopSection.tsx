import { useEffect, useState } from 'react'
import { newLaptopCode, unlinkLaptop, type LaptopConnection } from '../../lib/api'

type Props = { laptop: LaptopConnection; onChange: () => Promise<void>; onError: (error: unknown) => void }

export default function LaptopSection({ laptop, onChange, onError }: Props) {
  const [code, setCode] = useState<string | null>(null)
  const [asking, setAsking] = useState(false)

  // While a code is shown, look for the laptop program.
  useEffect(() => {
    if (!code || laptop.online) return
    const timer = setInterval(() => void onChange(), 2000)
    return () => clearInterval(timer)
  }, [code, laptop.online, onChange])

  async function run(work: () => Promise<void>) {
    onError(null)
    try {
      await work()
    } catch (error) {
      onError(error)
    }
  }

  const control = laptop.apps.filter((app) => app.access === 'control').map((app) => app.name)
  const open = laptop.apps.filter((app) => app.access === 'open_only').map((app) => app.name)

  return (
    <section aria-label="Laptop">
      <h2>This laptop</h2>
      <p role="status">
        {!laptop.linked && 'Not linked'}
        {laptop.linked && laptop.online && <>Connected: <strong>{laptop.name}</strong></>}
        {laptop.linked && !laptop.online &&
          'Linked, but the laptop program is not open. Open A1 laptop on that computer.'}
      </p>
      {laptop.linked && laptop.online && laptop.apps.length === 0 && (
        <p>No apps are allowed yet. Choose them in the A1 laptop control window.</p>
      )}
      {control.length > 0 && <p>A1 may open and control: {control.join(', ')}</p>}
      {open.length > 0 && <p>A1 may only open: {open.join(', ')}</p>}
      {code && !laptop.online && (
        <ol className="plain">
          <li>
            On the Windows laptop, <a href="/api/devices/download" download>download A1 laptop</a> and open
            it. If Windows says it protected your PC, click More info, then Run anyway. (With A1's code
            folder, you can open companions\windows\start.cmd instead.)
          </li>
          <li>Check that A1's address there is <strong>{location.host}</strong>.</li>
          <li>Type this code there: <strong className="code">{code.slice(0, 4)} {code.slice(4)}</strong></li>
          <li>Choose which apps A1 may use.</li>
        </ol>
      )}
      <div className="actions">
        {!(laptop.linked && laptop.online) && (
          <button
            type="button"
            className="primary"
            onClick={() => void run(async () => setCode((await newLaptopCode()).code))}
          >
            {laptop.linked ? 'Link again' : 'Link this laptop'}
          </button>
        )}
        {laptop.linked && !asking && (
          <button type="button" onClick={() => setAsking(true)}>Unlink</button>
        )}
        {asking && (
          <>
            <button
              type="button"
              onClick={() => {
                setAsking(false)
                setCode(null)
                void run(async () => {
                  await unlinkLaptop()
                  await onChange()
                })
              }}
            >
              Yes, unlink
            </button>
            <button type="button" onClick={() => setAsking(false)}>Keep</button>
          </>
        )}
      </div>
      <p className="hint">
        A1 asks before it controls an app. It reads the names and text in that app's window, and sends
        them to the AI service (Groq). It takes no pictures of your screen. To stop, press Stop or
        Ctrl+Alt+Esc.
      </p>
    </section>
  )
}
