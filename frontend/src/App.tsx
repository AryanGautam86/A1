import { useEffect, useRef, useState } from 'react'
import AdminPage from './features/admin/AdminPage'
import NormalMode from './features/chat/NormalMode'
import ChoosePage from './features/login/ChoosePage'
import AppsMode from './features/apps/AppsMode'
import PlatformMode from './features/platform/PlatformMode'
import FirstPage from './features/login/FirstPage'
import VoiceMode from './features/voice/VoiceMode'
import { getLogin, LOGIN_ENDED, logOut, type Login, type User } from './lib/api'
import { watchIdle } from './lib/idle'
import { setMe, useMe } from './lib/me'
import { go, goHome, isLoginStep, markLoginStep, replace, useRoute } from './lib/route'

const IN_NORMAL_MODE = /^#\/(chat|private|files|memory|rag|connections|overview)(\/|$)/

// Written when you log out, so that A1 also closes in other tabs.
const LOGGED_OUT = 'a1.logged-out'

/** Tells other tabs when a different person has logged in. */
function rememberUser(user: User) {
  if (localStorage.getItem('a1.user') !== user.id) localStorage.setItem('a1.user', user.id)
}

export default function App() {
  const [login, setLogin] = useState<Login | null>(null)
  const [failed, setFailed] = useState<string | null>(null)
  const { key } = useRoute()
  const loggedOut = login !== null && !login.user
  const me = useMe()
  // Every page reads the person from here, so that a new name or picture shows at once.
  useEffect(() => {
    setMe(login?.user ?? null)
  }, [login?.user])

  // Pages seen before logging in stay pages of the login, so that Back leads to them.
  useEffect(() => {
    if (loggedOut) markLoginStep()
  }, [loggedOut, key])

  // Opened while already logged in: A1 starts at the choice of the mode, whatever the address was,
  // and the first page goes behind it, so that Back shows it, as it does after logging in.
  // A refresh stays where it was.
  const loggedIn = Boolean(login?.user)
  useEffect(() => {
    const fresh = history.state === null // a new tab, or an address typed in
    if (loggedIn && (fresh || (location.hash === '' && (history.state?.depth ?? 0) === 0 && !isLoginStep()))) {
      replace('')
      markLoginStep()
      go('#/home')
    }
  }, [loggedIn])

  // An hour without use ends the login.
  useEffect(() => {
    if (!loggedIn) return
    return watchIdle(() => void leave())
  }, [loggedIn])

  useEffect(() => {
    let retry: ReturnType<typeof setTimeout>
    function check() {
      clearTimeout(retry)
      getLogin()
        .then((result) => {
          if (result.user) rememberUser(result.user)
          setLogin(result)
          setFailed(null)
        })
        .catch((error: Error) => {
          setFailed(
            error.message.includes('database')
              ? error.message
              : 'A1 is not running. Double-click Start A1 in the A1 folder.',
          )
          retry = setTimeout(check, 3000)
        })
    }
    // Another tab logged out, or someone else logged in there.
    const other = (event: StorageEvent) => (event.key === LOGGED_OUT || event.key === 'a1.user') && check()
    check()
    addEventListener(LOGIN_ENDED, check)
    addEventListener('storage', other)
    return () => {
      clearTimeout(retry)
      removeEventListener(LOGIN_ENDED, check)
      removeEventListener('storage', other)
    }
  }, [])

  async function leave() {
    await logOut()
    localStorage.setItem(LOGGED_OUT, String(Date.now()))
    setLogin((now) => now && { ...now, user: null })
    goHome()
  }

  if (!login?.user || isLoginStep()) {
    return (
      <FirstPage
        login={login}
        failed={failed}
        onLogin={(user) => {
          rememberUser(user)
          go('#/home')
          setLogin({ by_email: login?.by_email ?? false, old_login: false, user })
        }}
      />
    )
  }
  return (
    <Home
      key={login.user.id} name={me?.name ?? login.user.name} email={login.user.email}
      isAdmin={login.user.is_admin === true} onLogOut={leave}
    />
  )
}

type HomeProps = { name: string; email: string; isAdmin: boolean; onLogOut: () => Promise<void> }

function Home({ name, email, isAdmin, onLogOut }: HomeProps) {
  const { hash } = useRoute()
  // Where to return to from voice mode.
  const lastChat = useRef('#/chat')
  useEffect(() => {
    if (/^#\/(chat|private)/.test(hash)) lastChat.current = hash
  }, [hash])

  if (hash === '#/voice' || hash === '#/voice/private') {
    return (
      <main>
        <VoiceMode isPrivate={hash.endsWith('private')} onLeave={() => go(lastChat.current)} onLogOut={onLogOut} />
      </main>
    )
  }
  if (hash === '#/apps') return <AppsMode onLogOut={onLogOut} />
  if (hash === '#/platform' || hash.startsWith('#/platform/')) return <PlatformMode hash={hash} onLogOut={onLogOut} />
  // The admin panel is a page of its own, opened from the account corner.
  if (hash === '#/admin' && isAdmin) {
    return (
      <div className="normal admin-alone">
        <main>
          <header>
            <button type="button" className="back" data-track="admin:back" onClick={() => go('#/home')}>
              ← Back
            </button>
            <h1>Admin panel</h1>
          </header>
          <div className="page"><AdminPage /></div>
        </main>
      </div>
    )
  }
  if (!IN_NORMAL_MODE.test(hash)) {
    return <ChoosePage name={name} onLogOut={onLogOut} onChoose={(mode) => go(mode === 'normal' ? '#/chat' : `#/${mode}`)} />
  }
  return (
    <NormalMode
      name={name}
      email={email}
      isAdmin={isAdmin}
      onLogOut={onLogOut}
      onVoiceMode={() => go(lastChat.current === '#/private' ? '#/voice/private' : '#/voice')}
    />
  )
}
