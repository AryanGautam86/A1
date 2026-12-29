import { useEffect, useRef, useState, type ReactNode } from 'react'
import { CheckIcon, NewChatIcon, SearchIcon, SidebarIcon } from '../../Icons'
import { deleteChat, getChats, renameChat, type ChatTitle } from '../../lib/api'
import Logo from '../../Logo'
import { useMe } from '../../lib/me'
import Popup from '../../Popup'
import Avatar from '../account/Avatar'
import ChatRow from './ChatRow'
import { PAGES, type Page } from './pages'
import type { Tab } from '../settings/Settings'

const menuIcon = (path: string) => () => (
  <svg viewBox="0 0 24 24" aria-hidden="true" className="menu-icon"><path d={path} /></svg>
)
const GearIcon = menuIcon('M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z')
const SparkIcon = menuIcon('M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8zM19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8z')
const PlugIcon = menuIcon('M9 2v6M15 2v6M6 8h12v4a6 6 0 0 1-12 0zM12 18v4')
const HelpIcon = menuIcon('M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zM9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3M12 17h.01')
const SpeakerIcon = menuIcon('M11 5 6 9H2v6h4l5 4zM15.5 8.5a5 5 0 0 1 0 7M19 5a10 10 0 0 1 0 14')
const ChatIcon = menuIcon('M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2zM8 9h8M8 13h5')
const ExitIcon = menuIcon('M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9')

/** The A1 logo. It only offers the choice between the two modes. */
export function ModeMenu({ onVoiceMode }: { onVoiceMode: () => void }) {
  return (
    <Popup label="A1 mode" className="mode" hover button={<Logo colored />}>
      {(close) => (
        <>
          <button type="button" aria-current="true" onClick={close}>
            <span>Normal mode<small>Type or speak, and read the answers</small></span>
            <CheckIcon />
          </button>
          <button type="button" onClick={onVoiceMode}>
            <span>Voice mode<small>Say “A1”, then ask. It talks to you</small></span>
          </button>
        </>
      )}
    </Popup>
  )
}

type Props = {
  open: boolean
  name: string
  page: Page
  chatId: string | null
  version: number // changes when the list of chats may have changed
  readAloud: boolean
  onToggle: () => void
  onPage: (page: Page) => void
  onNewChat: () => void
  onOpenChat: (id: string) => void
  onDeleted: (id: string) => void
  onReadAloud: () => void
  onVoiceMode: () => void
  onLogOut: () => void
  email: string
  isAdmin: boolean
  onSettings: (tab: Tab) => void
  onSendFeedback: () => void
}

export default function Sidebar(props: Props) {
  const { open, page, version } = props
  const [chats, setChats] = useState<ChatTitle[] | null>(null)
  const [failed, setFailed] = useState(false)
  const [problem, setProblem] = useState<string | null>(null)
  const [search, setSearch] = useState<string | null>(null) // null: the search box is closed
  const box = useRef<HTMLInputElement>(null)

  useEffect(() => {
    let current = true
    getChats().then(
      (list) => {
        if (!current) return
        setChats(list)
        setFailed(false)
      },
      () => current && setFailed(true),
    )
    return () => {
      current = false
    }
  }, [version])

  async function change(work: () => Promise<void>) {
    setProblem(null)
    try {
      await work()
    } catch (error) {
      setProblem(error instanceof Error ? error.message : 'This did not work. Please try again.')
    }
  }

  const wanted = (search ?? '').trim().toLowerCase()
  const found = chats?.filter((chat) => chat.title.toLowerCase().includes(wanted))
  const me = useMe()
  const initials = props.name.split(/\s+/).map((word) => [...word][0]).slice(0, 2).join('').toUpperCase()

  const item = (label: string, icon: ReactNode, act: () => void, current = false) => (
    <button
      key={label} type="button" className="side-item" onClick={act}
      data-track={`sidebar:${label.toLowerCase().replaceAll(' ', '-')}`}
      aria-label={label} title={open ? undefined : label} aria-current={current ? 'page' : undefined}
    >
      {icon}
      {open && <span>{label}</span>}
    </button>
  )

  return (
    <aside className={open ? 'sidebar' : 'sidebar closed'} aria-label="Sidebar">
      <div className="side-top">
        <ModeMenu onVoiceMode={props.onVoiceMode} />
        {open && (
          <button
            type="button" className="icon" aria-label="Search chats" title="Search chats" data-track="sidebar:search"
            aria-pressed={search !== null}
            onClick={() => {
              setSearch(search === null ? '' : null)
              setTimeout(() => box.current?.focus())
            }}
          >
            <SearchIcon />
          </button>
        )}
        <button
          type="button" className="icon" onClick={props.onToggle} aria-expanded={open}
          aria-label={open ? 'Hide sidebar' : 'Show sidebar'} title={open ? 'Hide sidebar' : 'Show sidebar'}
        >
          <SidebarIcon />
        </button>
      </div>

      <nav aria-label="Pages">
        {item('New chat', <NewChatIcon />, props.onNewChat, page === 'chat' && props.chatId === null)}
        {PAGES.filter((entry) => entry.sidebar !== false && (!entry.admin || props.isAdmin)).map((entry) =>
          item(entry.label, entry.icon, () => props.onPage(entry.page), page === entry.page))}
      </nav>

      {open ? (
        <section className="recents" aria-label="Recent chats">
          <h2>Recents</h2>
          {search !== null && (
            <input
              ref={box} type="search" aria-label="Search chats by title" placeholder="Search by title"
              value={search} onChange={(event) => setSearch(event.target.value)}
              onKeyDown={(event) => event.key === 'Escape' && setSearch(null)}
            />
          )}
          {problem && <p className="error" role="alert">{problem}</p>}
          {failed && <p>Your chats could not be loaded.</p>}
          {!failed && chats?.length === 0 && <p>No chats yet</p>}
          {chats !== null && chats.length > 0 && found?.length === 0 && <p>No chat has this title</p>}
          {found?.map((chat) => (
            <ChatRow
              key={chat.id}
              chat={chat}
              current={page === 'chat' && chat.id === props.chatId}
              onOpen={() => props.onOpenChat(chat.id)}
              onRename={(title) => change(async () => {
                const saved = await renameChat(chat.id, title)
                setChats((list) => list && list.map((other) => (other.id === saved.id ? saved : other)))
              })}
              onDelete={() => change(async () => {
                await deleteChat(chat.id)
                setChats((list) => list && list.filter((other) => other.id !== chat.id))
                props.onDeleted(chat.id)
              })}
            />
          ))}
        </section>
      ) : <div className="recents" />}

      <Popup
        label="Account" className="account" hover
        button={<>{me ? <Avatar me={me} /> : <i aria-hidden="true">{initials}</i>}{open && <span>{props.name}</span>}</>}
      >
        {(close) => {
          const pick = (action: () => void) => () => {
            close()
            action()
          }
          return (
            <>
              <div className="who">
                {me ? <Avatar me={me} size="large" /> : <i aria-hidden="true">{initials}</i>}
                <span><strong>{props.name}</strong><small>{props.email}</small></span>
              </div>
              <hr />
              <button type="button" data-track="menu:settings" onClick={pick(() => props.onSettings('general'))}><GearIcon />Settings</button>
              <button type="button" data-track="menu:security" onClick={pick(() => props.onSettings('security'))}>
                <svg viewBox="0 0 24 24" aria-hidden="true" className="menu-icon"><path d="M6 11h12v10H6zM8 11V7a4 4 0 0 1 8 0v4M12 15v2" /></svg>Privacy and security
              </button>
              <button type="button" data-track="menu:personalization" onClick={pick(() => props.onPage('memory'))}><SparkIcon />Personalization</button>
              <button type="button" data-track="menu:connections" onClick={pick(() => props.onPage('connections'))}><PlugIcon />Connections</button>
              <button type="button" data-track="menu:help" onClick={pick(() => props.onSettings('help'))}><HelpIcon />Help</button>
              <button type="button" data-track="menu:send-feedback" onClick={pick(props.onSendFeedback)}><ChatIcon />Send feedback</button>
              <button type="button" data-track="menu:read-aloud" aria-pressed={props.readAloud} onClick={props.onReadAloud}>
                <SpeakerIcon />Read answers aloud: {props.readAloud ? 'on' : 'off'}
              </button>
              <hr />
              <button type="button" data-track="menu:log-out" onClick={pick(props.onLogOut)}><ExitIcon />Log out</button>
            </>
          )
        }}
      </Popup>
    </aside>
  )
}
