// Every page has its own address after the #, so the Back and Forward buttons of the browser work.
//
//   (empty)     first page, or the choice of the mode
//   #/login     #/signup  #/forgot  #/code
//   #/home      the choice of the mode, as a step after logging in, so that Back leads to the login
//   #/voice     #/chat    #/chat/<id>  #/private  #/files  #/memory  #/connections  #/overview
//
// The steps of the first page are marked `login`. Back shows them again, also when logged in.

import { useSyncExternalStore } from 'react'

const CHANGED = 'a1-route'

/** `key` is different for every step in the history, also when the address is the same. */
type Step = { key: string; depth: number; login?: boolean }

const step = (): Partial<Step> => history.state ?? {}
const address = (hash: string) => location.pathname + location.search + hash

function write(hash: string, method: 'pushState' | 'replaceState', next: Step) {
  history[method](next, '', address(hash))
  dispatchEvent(new Event(CHANGED))
}

/** Opens a page as a new step. `login`: a step of the first page. */
export function go(hash: string, login = false) {
  write(hash, 'pushState', { key: crypto.randomUUID(), depth: (step().depth ?? 0) + 1, ...(login && { login }) })
}

/** True if this step is a page of the login, which Back can lead to. */
export const isLoginStep = () => step().login === true

/** Marks the current step as a page of the login. */
export function markLoginStep() {
  if (!isLoginStep()) history.replaceState({ ...step(), login: true }, '')
}

/** Changes the address of the current step. A `key` that stays means: still the same page. */
export function replace(hash: string, key: string = crypto.randomUUID()) {
  write(hash, 'replaceState', { key, depth: step().depth ?? 0 })
}

/** Back to the very first step, so that Back never leads into another account after logging out. */
export function goHome() {
  const depth = step().depth ?? 0
  if (depth === 0) {
    replace('')
    return
  }
  addEventListener('popstate', () => location.hash && replace(''), { once: true })
  history.go(-depth)
}

function subscribe(changed: () => void) {
  addEventListener('popstate', changed)
  addEventListener(CHANGED, changed)
  return () => {
    removeEventListener('popstate', changed)
    removeEventListener(CHANGED, changed)
  }
}

export function useRoute() {
  const now = useSyncExternalStore(subscribe, () => `${step().key ?? ''} ${location.hash}`)
  const [key, hash] = now.split(' ')
  return { key, hash }
}

// The browser allows sound and listening only after a click, so a refresh cannot stay in voice mode.
if (location.hash.startsWith('#/voice')) replace('')
