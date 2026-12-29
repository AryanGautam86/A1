import { useState } from 'react'
import { AdminIcon } from '../../Icons'
import { useMe } from '../../lib/me'
import { go } from '../../lib/route'
import Popup from '../../Popup'
import Settings, { type Tab } from '../settings/Settings'
import Avatar from './Avatar'

const icon = (path: string) => (
  <svg viewBox="0 0 24 24" aria-hidden="true" className="menu-icon"><path d={path} /></svg>
)
const PERSON = icon('M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21a8 8 0 0 1 16 0')
const LOCK = icon('M6 11h12v10H6zM8 11V7a4 4 0 0 1 8 0v4M12 15v2')
const EXIT = icon('M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9')
const READ_KEY = 'a1.read-aloud'

type Props = { onLogOut: () => Promise<void> }

/** Your account in the top left corner of the choice of the mode and of voice mode. */
export default function AccountCorner({ onLogOut }: Props) {
  const me = useMe()
  const [problem, setProblem] = useState<string | null>(null)
  const [settings, setSettings] = useState<Tab | null>(null)
  const [readAloud, setReadAloud] = useState(() => localStorage.getItem(READ_KEY) === 'yes')
  if (!me) return null

  const leave = () => void onLogOut().catch(() => setProblem('A1 could not log you out. Try again.'))

  return (
    <div className="account-corner">
      <Popup
        label="Account" className="account corner-account" hover
        button={<><Avatar me={me} /><span>{me.name.split(/\s+/)[0]}</span></>}
      >
        {(close) => {
          const pick = (action: () => void) => () => {
            close()
            action()
          }
          return (
            <>
              <div className="who">
                <Avatar me={me} size="large" />
                <span><strong>{me.name}</strong><small>Logged in as {me.email}</small></span>
              </div>
              <hr />
              <button type="button" data-track="corner:profile" onClick={pick(() => setSettings('account'))}>
                {PERSON}Profile settings
              </button>
              <button type="button" data-track="corner:security" onClick={pick(() => setSettings('security'))}>
                {LOCK}Privacy and security
              </button>
              {me.is_admin === true && (
                <button type="button" data-track="corner:admin" onClick={pick(() => go('#/admin'))}>
                  <span className="menu-icon"><AdminIcon /></span>Admin panel
                </button>
              )}
              <hr />
              <button type="button" data-track="corner:log-out" onClick={pick(leave)}>{EXIT}Log out</button>
            </>
          )
        }}
      </Popup>
      {problem && <p className="error corner-problem" role="alert">{problem}</p>}
      {settings && (
        <Settings
          tab={settings} name={me.name} email={me.email} readAloud={readAloud}
          onTab={setSettings}
          onReadAloud={() => {
            localStorage.setItem(READ_KEY, readAloud ? 'no' : 'yes')
            setReadAloud(!readAloud)
          }}
          onOpen={(page) => {
            setSettings(null)
            go(`#/${page}`)
          }}
          onChatsDeleted={() => {}}
          onLogOut={() => {
            setSettings(null)
            leave()
          }}
          onClose={() => setSettings(null)}
        />
      )}
    </div>
  )
}
