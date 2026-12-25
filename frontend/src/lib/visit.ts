// Where this visit came from, kept for the sign-up or login that follows (admin dashboard only).
// Just the other website's name, such as "google.com", or the ?ref= / ?utm_source= tag of a link.
const KEY = 'a1.came-from'

export function noteVisit() {
  if (sessionStorage.getItem(KEY)) return
  const tag = new URLSearchParams(location.search)
  let from = tag.get('ref') ?? tag.get('utm_source') ?? ''
  if (!from && document.referrer) {
    try {
      const host = new URL(document.referrer).hostname
      if (host !== location.hostname) from = host
    } catch {
      // not an address
    }
  }
  sessionStorage.setItem(KEY, from.toLowerCase().replace(/^www\./, '').replace(/[^a-z0-9._-]/g, '').slice(0, 60) || 'direct')
}

export function visit() {
  let timeZone = ''
  try {
    timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone ?? ''
  } catch {
    // an old browser
  }
  return { time_zone: /^[A-Za-z0-9_+/-]{1,64}$/.test(timeZone) ? timeZone : null, came_from: sessionStorage.getItem(KEY) }
}
