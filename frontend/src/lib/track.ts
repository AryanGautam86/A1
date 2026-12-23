// Counts clicks and page views for the admin dashboard. Only fixed names are sent, such as
// 'choose:voice' or 'page:files', from `data-track` on buttons; never text that someone typed.

const NAME = /^[a-z0-9_.:-]{1,60}$/
let queue: string[] = []
let timer: ReturnType<typeof setTimeout> | undefined

function flush() {
  timer = undefined
  if (!queue.length) return
  const names = queue.slice(0, 50)
  queue = queue.slice(50)
  // keepalive: also sent while the page closes. A logged-out page is refused, which is fine.
  void fetch('/api/events', {
    method: 'POST', keepalive: true, headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ names }),
  }).catch(() => {})
  if (queue.length) flush()
}

export function track(name: string) {
  if (!NAME.test(name)) return
  queue.push(name)
  timer ??= setTimeout(flush, 4000)
}

/** A short name for the page, without ids: '#/chat/123' is 'page:chat'. */
function page() {
  const first = location.hash.replace(/^#\/?/, '').split('/')[0]
  return `page:${first || 'home'}`
}

let shown = ''
function viewed() {
  const now = page()
  if (now !== shown) track((shown = now))
}

export function startTracking() {
  addEventListener('click', (event) => {
    const element = (event.target as Element | null)?.closest?.('[data-track]')
    const name = element?.getAttribute('data-track')
    if (name) track(name)
  }, { capture: true })
  addEventListener('popstate', viewed)
  addEventListener('a1-route', viewed)
  addEventListener('pagehide', flush)
  viewed()
}
