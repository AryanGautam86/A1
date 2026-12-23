// A login ends after 30 minutes without use. The page notices use (mouse, keys, touch, voice
// commands) and tells the server about it once a minute; the server ends a login it has not
// heard about for 30 minutes, also when the page was closed.

const IDLE_MS = 30 * 60 * 1000
const CHECK_MS = 30 * 1000
const BEAT_MS = 60 * 1000
// Shared by all tabs, so that using A1 in one tab keeps the others logged in too.
const ACTIVE = 'a1.active'
// Read once by the first page, to say why it is shown.
export const IDLE_NOTE = 'a1.idle-logout'

let lastActive = Date.now()

/** Marks the person as using A1. Also for things done without the mouse, such as speaking. */
export function markActive() {
  const now = Date.now()
  if (now - lastActive < 5000) return
  lastActive = now
  localStorage.setItem(ACTIVE, String(now))
}

const latest = () => Math.max(lastActive, Number(localStorage.getItem(ACTIVE)) || 0)

/** Runs while logged in. `onIdle` logs out. Returns the function that stops it. */
export function watchIdle(onIdle: () => void) {
  lastActive = 0
  markActive()
  let beat = Date.now()
  let ended = false

  function end() {
    if (ended) return
    ended = true
    sessionStorage.setItem(IDLE_NOTE, '1')
    onIdle()
  }

  async function check() {
    const last = latest()
    if (Date.now() - last > IDLE_MS) {
      end()
      return
    }
    if (last > beat && Date.now() - beat >= BEAT_MS) {
      beat = Date.now()
      const response = await fetch('/api/login/alive', { method: 'POST' }).catch(() => null)
      if (response?.status === 401) end()
    }
  }

  const used = () => markActive()
  const visible = () => document.visibilityState === 'visible' && void check()
  const events = ['pointerdown', 'pointermove', 'keydown', 'wheel', 'touchstart', 'scroll'] as const
  for (const name of events) addEventListener(name, used, { passive: true, capture: true })
  document.addEventListener('visibilitychange', visible)
  const timer = setInterval(() => void check(), CHECK_MS)
  return () => {
    ended = true
    clearInterval(timer)
    for (const name of events) removeEventListener(name, used, { capture: true })
    document.removeEventListener('visibilitychange', visible)
  }
}
