import { useState, type FormEvent } from 'react'
import Logo from '../../Logo'
import { confirmSignUp, finishReset, logIn, signUp, startReset, type Login, type User } from '../../lib/api'
import { IDLE_NOTE } from '../../lib/idle'
import { go, useRoute } from '../../lib/route'

type Props = { login: Login | null; failed: string | null; onLogin: (user: User) => void }
type View = 'start' | 'login' | 'signup' | 'forgot' | 'code' | 'confirm'

const VIEWS: View[] = ['login', 'signup', 'forgot', 'code', 'confirm']
const SUBMIT = {
  login: 'Log in', signup: 'Sign up', forgot: 'Get a code', code: 'Save new password', confirm: 'Confirm email',
}

export default function FirstPage({ login, failed, onLogin }: Props) {
  const { hash } = useRoute()
  const asked = VIEWS.find((name) => hash === `#/${name}`) ?? 'start'
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [code, setCode] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  // Said once, after A1 logged out by itself.
  const [idleNote] = useState(() => {
    const was = sessionStorage.getItem(IDLE_NOTE) !== null
    sessionStorage.removeItem(IDLE_NOTE)
    return was
  })

  // The code belongs to an email, which is gone after a refresh.
  const view: View = asked === 'code' && !email ? 'forgot' : asked === 'confirm' && !email ? 'signup' : asked

  // Also for Back and Forward. The email stays, because the next form needs it too.
  const [shown, setShown] = useState(view)
  if (shown !== view) {
    setShown(view)
    setPassword('')
    setCode('')
    setError(null)
    setBusy(false)
  }

  const show = (next: View) => go(`#/${next}`, true)

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (view === 'signup' && !name.trim()) {
      setError('Please type your name.')
      return
    }
    setBusy(true)
    setError(null)
    try {
      if (view === 'forgot') {
        await startReset(email)
        show('code')
      } else if (view === 'signup') {
        const answer = await signUp(name.trim(), email, password)
        if ('user' in answer) {
          onLogin(answer.user)
          return
        }
        show('confirm')
      } else {
        const { user } = await (
          view === 'code' ? finishReset(email, code.trim(), password)
          : view === 'confirm' ? confirmSignUp(email, code.trim())
          : logIn(email, password)
        )
        onLogin(user)
        return
      }
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : 'This did not work. Please try again.')
    }
    setBusy(false)
  }

  const forgot = (
    <button type="button" className="link" onClick={() => show('forgot')}>Forgot password?</button>
  )

  return (
    <div className="first">
      <Logo state="calm" colored />
      <div className="pitch">
        <p className="eyebrow">
          <span className="bars" aria-hidden="true"><i /><i /><i /></span>
          Voice mode <span className="dot" aria-hidden="true">·</span> Normal mode
        </p>
        <h1><span className="soft">Just say</span> <span className="brand">A1.</span></h1>
        <p>
          Ask out loud or type. A1 finds places, reads your files, handles email and your calendar,
          and works this laptop for you. It asks before it sends anything.
        </p>
        <ul className="features" aria-label="What A1 does">
          <li>Voice and chat</li>
          <li>Places and photos</li>
          <li>Email and calendar</li>
          <li>Works your laptop</li>
        </ul>
        {failed && <p role="alert">{failed} This page continues by itself.</p>}
        {idleNote && !failed && (
          <p className="idle-note" role="status">You were logged out after an hour without use. Please log in again.</p>
        )}

        {login && view === 'start' && (
          <>
            <div className="entry">
              <button type="button" className="primary large" onClick={() => show('login')}>Log in</button>
              <button type="button" className="large" onClick={() => show('signup')}>Sign up</button>
            </div>
            {forgot}
          </>
        )}

        {login && view !== 'start' && (
          <form key={view} className="login" onSubmit={submit}>
            {view === 'signup' && login.old_login && (
              <p>Did you use A1 here before? Sign up with the same password, and your old chats and files move into your new account.</p>
            )}
            {view === 'forgot' && <p>Type your email. A1 gives you a code to choose a new password.</p>}
            {view === 'code' && (
              <p>
                {login.by_email ? (
                  <>If {email} has an account, a code is on its way there. Check your spam folder too.</>
                ) : (
                  <>If {email} has an account, the code is now in the file <code>data/reset-code.txt</code> in the A1 folder.</>
                )}{' '}
                It works for 10 minutes.
              </p>
            )}
            {view === 'confirm' && (
              <p>We sent an 8-digit code to {email}. Type it here to finish signing up. Check your spam folder too. It works for 10 minutes.</p>
            )}
            {view === 'signup' && (
              <label>
                Your name
                <input
                  autoFocus required maxLength={40} autoComplete="name" value={name}
                  onChange={(event) => setName(event.target.value)}
                />
              </label>
            )}
            {view !== 'code' && view !== 'confirm' && (
              <label>
                Email
                <input
                  type="email" required maxLength={200} autoFocus={view !== 'signup'}
                  autoComplete={view === 'signup' ? 'email' : 'username'} value={email}
                  onChange={(event) => setEmail(event.target.value)}
                />
              </label>
            )}
            {(view === 'code' || view === 'confirm') && (
              <label>
                8-digit code
                <input
                  autoFocus required inputMode="numeric" autoComplete="one-time-code"
                  pattern="\s*[0-9]{8}\s*" title="8 digits" value={code}
                  onChange={(event) => setCode(event.target.value)}
                />
              </label>
            )}
            {view !== 'forgot' && view !== 'confirm' && (
              <label>
                {view === 'login' ? 'Password' : `${view === 'code' ? 'New password' : 'Password'} (8 or more characters)`}
                <input
                  type="password" required minLength={view === 'login' ? 1 : 8} maxLength={200}
                  autoComplete={view === 'login' ? 'current-password' : 'new-password'}
                  value={password} onChange={(event) => setPassword(event.target.value)}
                />
              </label>
            )}
            <button type="submit" className="primary large" disabled={busy}>{SUBMIT[view]}</button>
            {error && <p className="error" role="alert">{error}</p>}
            {view === 'login' && forgot}
            {view === 'login' && (
              <button type="button" className="link" onClick={() => show('signup')}>New here? Sign up</button>
            )}
            {view === 'code' && (
              <button type="button" className="link" onClick={() => show('forgot')}>Get a new code</button>
            )}
            {view === 'confirm' && (
              <button type="button" className="link" onClick={() => show('signup')}>Wrong email or no code? Sign up again</button>
            )}
            {view !== 'login' && (
              <button type="button" className="link" onClick={() => show('login')}>
                {view === 'signup' ? 'Already have an account? Log in' : 'Back to log in'}
              </button>
            )}
          </form>
        )}
      </div>
    </div>
  )
}
