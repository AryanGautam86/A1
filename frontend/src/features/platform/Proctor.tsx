import { useEffect, useRef, useState } from 'react'
import { getProctorLog, photoAddress, sendFlag, sendPhoto, type FlagKind, type Proctoring, type ProctorLog } from '../../lib/api'
import { checksText, ownDialog } from './kinds'

// Proctoring is off unless the organizer turns parts of it on. The person always sees what is
// on, agrees before starting, and sees their own camera while it runs. No sound is recorded:
// the microphone is only used to notice long loud sound.

const PHOTO_EVERY = 60_000
const LOUD_LEVEL = 0.12      // loudness (0..1) that counts as loud
const LOUD_FOR = 3000        // milliseconds of loud sound before it is flagged
const QUIET_AFTER_FLAG = 30_000

function media(p: Proctoring) {
  return navigator.mediaDevices.getUserMedia({
    video: p.camera ? { width: { ideal: 320 }, height: { ideal: 240 }, facingMode: 'user' } : false,
    audio: p.microphone ? { echoCancellation: true, noiseSuppression: false } : false,
  })
}

/** Follows the loudness of the microphone, 0 to 1, about four times a second. */
function listen(stream: MediaStream, onLevel: (level: number) => void) {
  if (!stream.getAudioTracks().length) return () => undefined
  const context = new AudioContext()
  const analyser = context.createAnalyser()
  analyser.fftSize = 1024
  context.createMediaStreamSource(stream).connect(analyser)
  const samples = new Float32Array(analyser.fftSize)
  const timer = setInterval(() => {
    analyser.getFloatTimeDomainData(samples)
    let sum = 0
    for (const v of samples) sum += v * v
    onLevel(Math.min(1, Math.sqrt(sum / samples.length) * 3))
  }, 250)
  return () => {
    clearInterval(timer)
    void context.close()
  }
}

function why(error: unknown) {
  const name = (error as DOMException)?.name
  if (name === 'NotAllowedError') return 'Permission was refused. Allow the camera and microphone for this site (the icon in the address bar), then try again.'
  if (name === 'NotFoundError') return 'No camera or microphone was found on this device.'
  if (name === 'NotReadableError') return 'Another app is using the camera or microphone. Close it and try again.'
  return 'The camera or microphone could not start.'
}

/** Before starting a proctored event: what is checked, a preview, and the person's agreement. */
export function ProctorCheck({ proctoring, minutes, onAgree, onCancel }: {
  proctoring: Proctoring; minutes: number | null; onAgree: () => void; onCancel: () => void
}) {
  const needsMedia = proctoring.camera || proctoring.microphone
  const video = useRef<HTMLVideoElement>(null)
  const [ready, setReady] = useState(!needsMedia)
  const [problem, setProblem] = useState<string | null>(null)
  const [level, setLevel] = useState(0)
  const [agreed, setAgreed] = useState(false)
  const [tries, setTries] = useState(0)

  useEffect(() => {
    if (!needsMedia) return
    let stream: MediaStream | null = null
    let stopListening = () => undefined as void
    let current = true
    media(proctoring).then(
      (got) => {
        if (!current) {
          got.getTracks().forEach((t) => t.stop())
          return
        }
        stream = got
        const missing = proctoring.camera && !got.getVideoTracks().length ? 'No camera was found on this device.'
          : proctoring.microphone && !got.getAudioTracks().length ? 'No microphone was found on this device.' : null
        if (missing) {
          setProblem(missing)
          return
        }
        if (video.current) video.current.srcObject = got
        stopListening = listen(got, setLevel)
        setProblem(null)
        setReady(true)
      },
      (error) => current && setProblem(why(error)),
    )
    return () => {
      current = false
      stopListening()
      stream?.getTracks().forEach((t) => t.stop())
    }
  }, [needsMedia, proctoring, tries])

  return (
    <div className="proctor-backdrop" role="dialog" aria-modal="true" aria-labelledby="proctor-title">
      <div className="proctor-dialog">
        <h2 id="proctor-title">This event is proctored</h2>
        <p>The organizer turned on these checks:</p>
        <ul className="proctor-list">
          {proctoring.camera && <li><strong>Camera</strong>: a small photo about once a minute. Only the organizer sees the photos.</li>}
          {proctoring.microphone && <li><strong>Microphone</strong>: long loud sound or talking is noted. No sound is recorded.</li>}
          {proctoring.screen && (
            <li><strong>Tab switches and full screen</strong>: leaving this page, switching to another app, leaving full screen and pasting text are noted.</li>
          )}
        </ul>
        {needsMedia && (
          <div className="proctor-preview">
            {proctoring.camera && <video ref={video} autoPlay muted playsInline aria-label="Your camera" />}
            {proctoring.microphone && (
              <div className="proctor-level" aria-label="Microphone level">
                <span>Microphone</span>
                <div className="progress-bar"><span style={{ width: `${Math.round(level * 100)}%` }} /></div>
              </div>
            )}
            {problem && (
              <p className="form-problem" role="alert">
                {problem} <button type="button" className="link" onClick={() => setTries((n) => n + 1)}>Try again</button>
              </p>
            )}
            {!problem && !ready && <p className="editor-hint">Asking for the camera and microphone…</p>}
          </div>
        )}
        <p className="editor-hint">
          {minutes ? `You will have ${minutes} minutes, and the timer does not stop. ` : ''}
          Keep this tab open in front until you finish. What is noted goes only to the organizer, and is deleted with the event.
        </p>
        <label className="check">
          <input type="checkbox" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} />
          I understand and agree to these checks.
        </label>
        <div className="proctor-actions">
          <button type="button" onClick={onCancel}>Not now</button>
          <button type="button" className="platform-new" disabled={!agreed || !ready} onClick={onAgree}>Start</button>
        </div>
      </div>
    </div>
  )
}

/** While a proctored event is taken: the checks, a visible badge and the person's own camera. */
export function Proctor({ id, proctoring, active }: { id: string; proctoring: Proctoring; active: boolean }) {
  const video = useRef<HTMLVideoElement>(null)
  const [stream, setStream] = useState<MediaStream | null>(null)
  const [lost, setLost] = useState<string | null>(null)
  const [fullscreen, setFullscreen] = useState(() => Boolean(document.fullscreenElement))
  const [again, setAgain] = useState(0)
  const needsMedia = proctoring.camera || proctoring.microphone

  // Camera and microphone
  useEffect(() => {
    if (!active || !needsMedia) return
    let current = true
    let got: MediaStream | null = null
    media(proctoring).then(
      (s) => {
        if (!current) {
          s.getTracks().forEach((t) => t.stop())
          return
        }
        got = s
        setStream(s)
        setLost(null)
        for (const track of s.getTracks()) {
          track.addEventListener('ended', () => {
            const camera = track.kind === 'video'
            void sendFlag(id, camera ? 'camera_off' : 'microphone_off')
            setLost(camera ? 'Your camera turned off.' : 'Your microphone turned off.')
          })
        }
      },
      () => {
        if (!current) return
        void sendFlag(id, proctoring.camera ? 'camera_off' : 'microphone_off', 'could not start')
        setLost('The camera or microphone is off. The organizer will see this.')
      },
    )
    return () => {
      current = false
      got?.getTracks().forEach((t) => t.stop())
      setStream(null)
    }
  }, [active, needsMedia, proctoring, id, again])

  useEffect(() => {
    if (video.current && stream) video.current.srcObject = stream
  }, [stream])

  // A small photo about once a minute, the first soon after starting
  useEffect(() => {
    if (!stream || !proctoring.camera) return
    const canvas = document.createElement('canvas')
    canvas.width = 240
    canvas.height = 180
    const take = () => {
      const v = video.current
      if (!v || v.readyState < 2) return
      canvas.getContext('2d')?.drawImage(v, 0, 0, canvas.width, canvas.height)
      canvas.toBlob((blob) => blob && void sendPhoto(id, blob), 'image/jpeg', 0.6)
    }
    const first = setTimeout(take, 5000)
    const timer = setInterval(take, PHOTO_EVERY)
    return () => {
      clearTimeout(first)
      clearInterval(timer)
    }
  }, [stream, proctoring.camera, id])

  // Long loud sound
  useEffect(() => {
    if (!stream || !proctoring.microphone) return
    let loudSince = 0
    let quietUntil = 0
    return listen(stream, (level) => {
      const now = Date.now()
      if (level < LOUD_LEVEL) {
        loudSince = 0
        return
      }
      loudSince ||= now
      if (now - loudSince >= LOUD_FOR && now > quietUntil) {
        void sendFlag(id, 'loud', `${Math.round((now - loudSince) / 1000)} s of loud sound`)
        quietUntil = now + QUIET_AFTER_FLAG
        loudSince = 0
      }
    })
  }, [stream, proctoring.microphone, id])

  // Leaving the page, the window or full screen, and pasting
  useEffect(() => {
    if (!active || !proctoring.screen) return
    let hiddenAt = 0
    let lastBlur = 0
    const visibility = () => {
      if (document.visibilityState === 'hidden') {
        hiddenAt = Date.now()
        void sendFlag(id, 'left_page')
      } else if (hiddenAt) {
        void sendFlag(id, 'back_on_page', `away ${Math.round((Date.now() - hiddenAt) / 1000)} s`)
        hiddenAt = 0
      }
    }
    const blur = () => {
      // Leaving the tab is noted above; this is another app or window while the tab shows.
      if (document.visibilityState === 'visible' && !ownDialog.open && Date.now() - lastBlur > 10_000) {
        lastBlur = Date.now()
        void sendFlag(id, 'left_window')
      }
    }
    const screenChange = () => {
      const on = Boolean(document.fullscreenElement)
      setFullscreen(on)
      if (!on) void sendFlag(id, 'left_fullscreen')
    }
    const paste = (e: ClipboardEvent) => {
      const length = e.clipboardData?.getData('text').length ?? 0
      if (length) void sendFlag(id, 'pasted', `${length} characters`)
    }
    document.addEventListener('visibilitychange', visibility)
    window.addEventListener('blur', blur)
    document.addEventListener('fullscreenchange', screenChange)
    document.addEventListener('paste', paste, true)
    return () => {
      document.removeEventListener('visibilitychange', visibility)
      window.removeEventListener('blur', blur)
      document.removeEventListener('fullscreenchange', screenChange)
      document.removeEventListener('paste', paste, true)
    }
  }, [active, proctoring.screen, id])

  // Leave full screen when the test ends
  useEffect(() => {
    if (!active && document.fullscreenElement) void document.exitFullscreen().catch(() => undefined)
  }, [active])

  if (!active) return null
  return (
    <>
      <div className="proctor-corner" aria-live="polite">
        <span className="proctor-badge" title={`Checks on: ${checksText(proctoring)}`}>● Proctored</span>
        {proctoring.camera && <video ref={video} autoPlay muted playsInline aria-label="Your camera, as the organizer's photos see it" />}
        {!proctoring.camera && proctoring.microphone && <video ref={video} hidden muted />}
      </div>
      {lost && (
        <div className="proctor-warning" role="alert">
          {lost} <button type="button" onClick={() => setAgain((n) => n + 1)}>Turn it back on</button>
        </div>
      )}
      {proctoring.screen && !fullscreen && (
        <div className="proctor-warning" role="status">
          This event asks you to stay in full screen.{' '}
          <button type="button" onClick={() => void document.documentElement.requestFullscreen().catch(() => undefined)}>
            Go full screen
          </button>
        </div>
      )}
    </>
  )
}

const FLAG_TEXT: Record<FlagKind, string> = {
  left_page: 'Left the test page',
  back_on_page: 'Came back to the test page',
  left_window: 'Switched to another window or app',
  left_fullscreen: 'Left full screen',
  pasted: 'Pasted text',
  camera_off: 'Camera turned off',
  microphone_off: 'Microphone turned off',
  loud: 'Loud sound or talking',
}

function into(startedAt: string | null, at: string) {
  if (!startedAt) return new Date(at).toLocaleTimeString()
  const s = Math.max(0, Math.round((Date.parse(at) - Date.parse(startedAt)) / 1000))
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')} in`
}

/** For the organizer: one person's flags and photos. */
export function ProctorLogView({ id, person }: { id: string; person: string }) {
  const [log, setLog] = useState<ProctorLog | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  useEffect(() => {
    let current = true
    getProctorLog(id, person).then((found) => current && setLog(found), (e: Error) => current && setProblem(e.message))
    return () => {
      current = false
    }
  }, [id, person])
  if (problem) return <p className="form-problem">{problem}</p>
  if (!log) return <p className="editor-hint">Opening the proctoring log…</p>
  return (
    <div className="proctor-log">
      <h4>Proctoring</h4>
      {log.flags.length === 0 ? (
        <p className="editor-hint">Nothing was noted.</p>
      ) : (
        <ol className="proctor-flags">
          {log.flags.map((f, i) => (
            <li key={i} className={f.kind === 'back_on_page' ? 'quiet' : ''}>
              <span className="proctor-time">{into(log.started_at, f.at)}</span>
              {FLAG_TEXT[f.kind]}{f.detail ? ` (${f.detail})` : ''}
            </li>
          ))}
        </ol>
      )}
      {log.photos.length > 0 && (
        <div className="proctor-photos">
          {log.photos.map((p) => (
            <a key={p.id} href={photoAddress(id, p.id)} target="_blank" rel="noreferrer">
              <img src={photoAddress(id, p.id)} alt={`Photo ${into(log.started_at, p.at)}`} loading="lazy" width={120} height={90} />
              <span>{into(log.started_at, p.at)}</span>
            </a>
          ))}
        </div>
      )}
    </div>
  )
}
