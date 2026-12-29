import { useEffect, useRef, useState } from 'react'
import { changePassword, deleteChat, getChats, getPermission, setPermission } from '../../lib/api'
import {
  getTheme, getVoiceName, getVoiceRate, setTheme, setVoiceName, setVoiceRate, type Theme,
} from '../../lib/settings'
import { removePicture, saveName, savePicture, useMe } from '../../lib/me'
import Avatar from '../account/Avatar'
import { speaker } from '../voice/speaker'

export type Tab = 'general' | 'voice' | 'data' | 'account' | 'security' | 'help'

const TABS: { tab: Tab; label: string }[] = [
  { tab: 'general', label: 'General' },
  { tab: 'voice', label: 'Voice' },
  { tab: 'data', label: 'Data controls' },
  { tab: 'account', label: 'Account' },
  { tab: 'security', label: 'Privacy and security' },
  { tab: 'help', label: 'Help' },
]

type Props = {
  tab: Tab
  name: string
  email: string
  readAloud: boolean
  onTab: (tab: Tab) => void
  onReadAloud: () => void
  onOpen: (page: 'memory' | 'files') => void
  onChatsDeleted: () => void
  onLogOut: () => void
  onClose: () => void
}

/** Settings, in a window over the chat, like other chat apps. */
export default function Settings(props: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    if (!dialog.current?.open) dialog.current?.showModal()
  }, [])

  return (
    <dialog
      ref={dialog} className="settings" aria-label="Settings"
      onClose={props.onClose}
      onClick={(event) => event.target === dialog.current && props.onClose()}
    >
      <div className="settings-box">
        <nav aria-label="Settings sections">
          <h2>Settings</h2>
          {TABS.map(({ tab, label }) => (
            <button
              key={tab} type="button" aria-current={props.tab === tab ? 'page' : undefined} data-track={`settings:${tab}`}
              onClick={() => props.onTab(tab)}
            >
              {label}
            </button>
          ))}
        </nav>
        <section>
          <header>
            <h3>{TABS.find((entry) => entry.tab === props.tab)?.label}</h3>
            <button type="button" className="icon close" aria-label="Close settings" onClick={props.onClose}>✕</button>
          </header>
          {props.tab === 'general' && <General {...props} />}
          {props.tab === 'voice' && <Voice />}
          {props.tab === 'data' && <Data {...props} />}
          {props.tab === 'account' && <Account {...props} />}
          {props.tab === 'security' && <Security />}
          {props.tab === 'help' && <Help />}
        </section>
      </div>
    </dialog>
  )
}

function Row({ label, note, children }: { label: string; note?: string; children: React.ReactNode }) {
  return (
    <div className="setting">
      <div>
        <strong>{label}</strong>
        {note && <small>{note}</small>}
      </div>
      <div className="control">{children}</div>
    </div>
  )
}

function General({ readAloud, onReadAloud }: Props) {
  const [theme, chooseTheme] = useState<Theme>(getTheme)
  return (
    <>
      <Row label="Theme" note="System follows the setting of this computer.">
        <select
          aria-label="Theme" value={theme}
          onChange={(event) => {
            const next = event.target.value as Theme
            setTheme(next)
            chooseTheme(next)
          }}
        >
          <option value="dark">Dark</option>
          <option value="light">Light</option>
          <option value="system">System</option>
        </select>
      </Row>
      <Row label="Read answers aloud" note="In Normal mode. Voice mode always speaks.">
        <button type="button" className="switch" role="switch" aria-checked={readAloud} aria-label="Read answers aloud" onClick={onReadAloud}>
          <span />
        </button>
      </Row>
    </>
  )
}

function Voice() {
  const [rate, chooseRate] = useState(getVoiceRate)
  const [voice, chooseVoice] = useState(getVoiceName)
  const [voices, setVoices] = useState(() => speechSynthesis.getVoices())
  useEffect(() => {
    const changed = () => setVoices(speechSynthesis.getVoices())
    speechSynthesis.addEventListener('voiceschanged', changed)
    return () => speechSynthesis.removeEventListener('voiceschanged', changed)
  }, [])
  const english = voices.filter((entry) => entry.lang.startsWith('en'))

  return (
    <>
      <Row label="Speaking speed" note={`${rate.toFixed(1)}× (1.0 is normal)`}>
        <input
          type="range" min={0.7} max={1.6} step={0.1} value={rate} aria-label="Speaking speed"
          onChange={(event) => {
            const next = Number(event.target.value)
            setVoiceRate(next)
            chooseRate(next)
          }}
        />
      </Row>
      <Row label="Voice" note="The voices built into this computer. Hindi answers use a Hindi voice.">
        <select
          aria-label="Voice" value={voice}
          onChange={(event) => {
            setVoiceName(event.target.value)
            chooseVoice(event.target.value)
          }}
        >
          <option value="">Usual voice</option>
          {english.map((entry) => <option key={entry.name} value={entry.name}>{entry.name}</option>)}
        </select>
      </Row>
      <Row label="Try it">
        <button
          type="button"
          onClick={() => {
            speaker.stop()
            speaker.add('Hello, I am A1. This is how I sound.\n')
          }}
        >
          Play
        </button>
      </Row>
    </>
  )
}

function Data({ onOpen, onChatsDeleted }: Props) {
  const [state, setState] = useState<'idle' | 'asking' | 'deleting' | 'done' | 'failed'>('idle')

  async function deleteAll() {
    setState('deleting')
    try {
      // The list holds the most recent chats, so it is read again until nothing is left.
      // Normal chats and Agentic RAG chats.
      for (const kind of ['chat', 'rag'] as const) {
        for (let round = 0; round < 50; round++) {
          const chats = await getChats(kind)
          if (!chats.length) break
          for (const chat of chats) await deleteChat(chat.id)
        }
      }
      setState('done')
      onChatsDeleted()
    } catch {
      setState('failed')
    }
  }

  return (
    <>
      <Row label="Memory" note="What A1 remembers about you, to help in later chats.">
        <button type="button" onClick={() => onOpen('memory')}>Manage</button>
      </Row>
      <Row label="Files" note="The files you gave A1 to read.">
        <button type="button" onClick={() => onOpen('files')}>Manage</button>
      </Row>
      <Row
        label="Delete all chats"
        note={
          state === 'done' ? 'All chats are deleted.'
          : state === 'failed' ? 'Not all chats could be deleted. Please try again.'
          : 'Memory and files stay. This cannot be undone.'
        }
      >
        {state === 'asking' ? (
          <span className="confirm">
            <button type="button" className="danger" onClick={() => void deleteAll()}>Delete all</button>
            <button type="button" onClick={() => setState('idle')}>Cancel</button>
          </span>
        ) : (
          <button type="button" className="danger" disabled={state === 'deleting'} onClick={() => setState('asking')}>
            {state === 'deleting' ? 'Deleting…' : 'Delete all'}
          </button>
        )}
      </Row>
    </>
  )
}

function Account({ name, email, onLogOut, onTab }: Props) {
  const me = useMe()
  const file = useRef<HTMLInputElement>(null)
  const [editing, setEditing] = useState<string | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const run = (job: () => Promise<void>) => {
    setProblem(null)
    return job().then(() => true, (error: Error) => {
      setProblem(error.message)
      return false
    })
  }
  const shownName = me?.name ?? name
  return (
    <>
      <Row label="Profile picture" note="Shown in your account menu. JPG, PNG or WebP.">
        <span className="picture-row">
          {me && <Avatar me={me} size="large" />}
          <button type="button" onClick={() => file.current?.click()}>{me?.picture ? 'Change' : 'Add picture'}</button>
          {me?.picture && <button type="button" onClick={() => void run(removePicture)}>Remove</button>}
          <input
            ref={file} type="file" accept="image/jpeg,image/png,image/webp" hidden
            onChange={(event) => {
              const chosen = event.target.files?.[0]
              event.target.value = ''
              if (chosen) void run(() => savePicture(chosen))
            }}
          />
        </span>
      </Row>
      <Row label="Name">
        {editing === null ? (
          <span className="picture-row">
            <span className="value">{shownName}</span>
            <button type="button" onClick={() => setEditing(shownName)}>Edit</button>
          </span>
        ) : (
          <form
            className="picture-row"
            onSubmit={(event) => {
              event.preventDefault()
              void run(() => saveName(editing.trim())).then((saved) => saved && setEditing(null))
            }}
          >
            <input
              aria-label="Your name" autoFocus required maxLength={40} value={editing}
              onChange={(event) => setEditing(event.target.value)}
            />
            <button type="submit" className="primary">Save</button>
            <button type="button" onClick={() => setEditing(null)}>Cancel</button>
          </form>
        )}
      </Row>
      {problem && <p className="error" role="alert">{problem}</p>}
      <Row label="Email" note="The email you log in with."><span className="value">{email}</span></Row>
      <Row label="Password" note="Change it under Privacy and security.">
        <button type="button" onClick={() => onTab('security')}>Change password</button>
      </Row>
      <Row label="Log out" note="On this browser.">
        <button type="button" onClick={onLogOut}>Log out</button>
      </Row>
    </>
  )
}

function Security() {
  const [current, setCurrent] = useState('')
  const [password, setPassword] = useState('')
  const [again, setAgain] = useState('')
  const [show, setShow] = useState(false)
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState<string | null>(null)
  const [done, setDone] = useState(false)

  async function save(event: React.FormEvent) {
    event.preventDefault()
    setDone(false)
    if (password.length < 8) return setProblem('The new password needs at least 8 characters.')
    if (password !== again) return setProblem('The two new passwords are not the same.')
    setBusy(true)
    setProblem(null)
    try {
      await changePassword(current, password)
      setCurrent('')
      setPassword('')
      setAgain('')
      setDone(true)
    } catch (error) {
      setProblem((error as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const type = show ? 'text' : 'password'
  return (
    <>
      <form className="password-form" onSubmit={(event) => void save(event)}>
        <strong>Change password</strong>
        <small>The password you log in with. It is the same one you chose when you signed up.</small>
        <label>
          Current password
          <input type={type} autoComplete="current-password" required maxLength={200} value={current}
            onChange={(event) => setCurrent(event.target.value)} />
        </label>
        <label>
          New password
          <input type={type} autoComplete="new-password" required minLength={8} maxLength={200} value={password}
            onChange={(event) => setPassword(event.target.value)} />
        </label>
        <label>
          New password again
          <input type={type} autoComplete="new-password" required minLength={8} maxLength={200} value={again}
            onChange={(event) => setAgain(event.target.value)} />
        </label>
        <label className="show-password">
          <input type="checkbox" checked={show} onChange={() => setShow(!show)} /> Show passwords
        </label>
        {problem && <p className="error" role="alert">{problem}</p>}
        {done && <p className="saved" role="status">Your password was changed. Your other devices were logged out.</p>}
        <button type="submit" className="primary" disabled={busy}>{busy ? 'Saving…' : 'Change password'}</button>
      </form>
      <BrowserPermission />
      <Row label="Forgot your password?" note="Log out, then use “Forgot password?” on the first page."><span /></Row>
      <Row label="Your privacy" note="Only you see your chats, files and memories. Private chats are never remembered. Passwords are kept only scrambled.">
        <span />
      </Row>
    </>
  )
}

function BrowserPermission() {
  const [on, setOn] = useState<boolean | null>(null)
  const [here, setHere] = useState(false)
  useEffect(() => {
    let current = true
    getPermission().then((found) => {
      if (!current) return
      setHere(found.here)
      setOn(found.computer_control === true)
    }, () => {})
    return () => {
      current = false
    }
  }, [])
  if (!here) {
    return (
      <Row label="Browser and Windows settings" note="On a linked laptop, allow it in the A1 laptop program.">
        <span />
      </Row>
    )
  }
  return (
    <Row label="Browser and Windows settings" note="Let A1 handle browser tabs and windows, and turn Bluetooth, Wi-Fi, airplane mode and dark mode on or off on this computer when you ask. It never closes its own tab.">
      <button
        type="button" role="switch" aria-checked={on === true} disabled={on === null}
        onClick={() => {
          const next = !on
          setOn(next)
          void setPermission(next).catch(() => setOn(!next))
        }}
      >
        {on ? 'On' : 'Off'}
      </button>
    </Row>
  )
}

function Help() {
  return (
    <ul className="help">
      <li><strong>Voice mode:</strong> say “A1”, then ask. Say “A1, stop” to interrupt.</li>
      <li><strong>Normal mode:</strong> type, or press the microphone and speak.</li>
      <li><strong>Approvals:</strong> A1 asks before it sends, deletes or changes anything. Messages need a click, or “approve” in Voice mode.</li>
      <li><strong>Private chat:</strong> the glasses button at the top right. A1 remembers nothing from it.</li>
      <li><strong>Your laptop:</strong> A1 can open apps, play songs, set timers and more on this computer.</li>
      <li><strong>Start A1:</strong> double-click “Start A1” in the A1 folder. The full guide is <code>docs/HOW-TO-USE.md</code> there.</li>
    </ul>
  )
}
