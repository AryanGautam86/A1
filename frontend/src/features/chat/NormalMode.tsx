import { useCallback, useEffect, useRef, useState } from 'react'
import { PrivateIcon, SidebarIcon } from '../../Icons'
import OverviewPage from '../activity/OverviewPage'
import ConnectionsPage from '../connections/ConnectionsPage'
import FilesPage from '../files/FilesPage'
import MemoryPage from '../memory/MemoryPage'
import RagPage from '../rag/RagPage'
import AdminPage from '../admin/AdminPage'
import { go, replace, useRoute } from '../../lib/route'
import Chat from './Chat'
import { PAGES, type Page } from './pages'
import Sidebar, { ModeMenu } from './Sidebar'
import { useChat } from './useChat'
import Settings, { type Tab } from '../settings/Settings'
import SendFeedback from '../feedback/SendFeedback'

const READ_KEY = 'a1.read-aloud'
const SIDEBAR_KEY = 'a1.sidebar'

// On a phone the sidebar lies over the chat, so it starts closed and closes after each choice.
const isPhone = () => matchMedia('(max-width: 48rem)').matches

type Props = { name: string; email: string; isAdmin: boolean; onLogOut: () => Promise<void>; onVoiceMode: () => void }

/** A sidebar that can be hidden, and the chat beside it. */
export default function NormalMode({ name, email, isAdmin, onLogOut, onVoiceMode }: Props) {
  const [settings, setSettings] = useState<Tab | null>(null)
  const [sendingFeedback, setSendingFeedback] = useState(false)
  const { key, hash } = useRoute()
  const [, first, chatId] = hash.split('/')
  const page: Page = PAGES.find((entry) => entry.page === first)?.page ?? 'chat'
  const isPrivate = first === 'private'
  const [activity, setActivity] = useState(0)
  const [open, setOpen] = useState(() => !isPhone() && localStorage.getItem(SIDEBAR_KEY) !== 'closed')
  const [readAloud, setReadAloud] = useState(() => localStorage.getItem(READ_KEY) === 'yes')
  const onActivity = useCallback(() => setActivity((n) => n + 1), [])
  const started = useRef(new Map<string, string>())
  const showing = useRef<string | null>(null)
  const onStarted = useCallback((id: string) => {
    const step = showing.current
    if (step === null) return
    started.current.set(step, id)
    if (history.state?.key === step && location.hash === '#/chat') replace(`#/chat/${id}`, step)
  }, [])
  const chat = useChat({ muted: !readAloud, voiceMode: false, startPrivate: isPrivate, onActivity, onStarted })
  const { openChat, newChat: clearChat } = chat

  // The step in the history whose chat is on screen, and the chats that began in an empty one.
  const shown = useRef<string | null>(null)
  useEffect(() => {
    if (page !== 'chat') return
    const began = started.current.get(key)
    if (began && !chatId && !isPrivate) {
      replace(`#/chat/${began}`, key)
      return
    }
    // Back from another page: the chat is still there, and may even be answering.
    if (shown.current === key) return
    shown.current = key
    showing.current = key
    if (chatId) openChat(chatId)
    else clearChat(isPrivate)
  }, [page, key, chatId, isPrivate, openChat, clearChat])

  // The list of chats changes when a message was sent, so it is read again after each answer.
  const [chats, setChats] = useState({ working: false, version: 0 })
  if (chats.working !== chat.working) setChats({ working: chat.working, version: chats.version + 1 })

  function toggle() {
    if (!isPhone()) localStorage.setItem(SIDEBAR_KEY, open ? 'closed' : 'open')
    setOpen(!open)
  }

  function show(next: string) {
    // A second click on the same page must not need a second click on Back.
    if (next !== hash || (next === '#/chat' && chat.items.length > 0)) go(next)
    if (isPhone()) setOpen(false)
  }

  return (
    <div className="normal">
      <Sidebar
        open={open}
        name={name}
        page={page}
        chatId={chat.conversationId}
        version={chats.version}
        readAloud={readAloud}
        email={email}
        isAdmin={isAdmin}
        onSettings={setSettings}
        onSendFeedback={() => setSendingFeedback(true)}
        onToggle={toggle}
        onPage={(next) => show(`#/${next}`)}
        onNewChat={() => show('#/chat')}
        onOpenChat={(id) => show(`#/chat/${id}`)}
        onDeleted={(id) => {
          if (id !== chat.conversationId) return
          if (page === 'chat') replace('#/chat')
          else {
            clearChat(false)
            shown.current = null
          }
        }}
        onReadAloud={() => {
          localStorage.setItem(READ_KEY, readAloud ? 'no' : 'yes')
          setReadAloud(!readAloud)
        }}
        onVoiceMode={onVoiceMode}
        onLogOut={() => void onLogOut().catch(() => chat.setError('A1 could not log you out. Try again.'))}
      />
      {open && <div className="shade" onClick={() => setOpen(false)} />}
      <main>
        <header>
          <div className="phone-only">
            <button type="button" className="icon" aria-label="Show sidebar" onClick={toggle}><SidebarIcon /></button>
            <ModeMenu onVoiceMode={onVoiceMode} />
          </div>
          {page !== 'chat' && <h1>{PAGES.find((entry) => entry.page === page)?.label}</h1>}
          {page === 'chat' && chat.isPrivate && <span className="badge">Private chat: not remembered</span>}
          <button
            type="button" className="icon private" aria-label="Private chat" aria-pressed={chat.isPrivate} data-track="chat:private"
            title={chat.isPrivate ? 'Leave the private chat' : 'New private chat'}
            onClick={() => show(chat.isPrivate ? '#/chat' : '#/private')}
          >
            <PrivateIcon />
          </button>
        </header>
        {/* The chat stays loaded, so a reply continues while you look at another page. */}
        <div className="page" hidden={page !== 'chat'}>
          <Chat chat={chat} name={name} onVoiceMode={onVoiceMode} />
        </div>
        {page === 'files' && <FilesPage />}
        {page === 'memory' && <MemoryPage />}
        {page === 'admin' && isAdmin && <AdminPage />}
        {page === 'rag' && (
          <RagPage
            name={name} muted={!readAloud} chatId={chatId} routeKey={key}
            onVoiceMode={onVoiceMode} onActivity={onActivity}
          />
        )}
        {page === 'connections' && <ConnectionsPage onChange={onActivity} />}
        {page === 'overview' && <OverviewPage version={activity} />}
      </main>
      {sendingFeedback && <SendFeedback onClose={() => setSendingFeedback(false)} />}
      {settings && (
        <Settings
          tab={settings} name={name} email={email} readAloud={readAloud}
          onTab={setSettings}
          onReadAloud={() => {
            localStorage.setItem(READ_KEY, readAloud ? 'no' : 'yes')
            setReadAloud(!readAloud)
          }}
          onOpen={(next) => {
            setSettings(null)
            show(`#/${next}`)
          }}
          onChatsDeleted={() => {
            setChats((now) => ({ ...now, version: now.version + 1 }))
            if (chatId) replace('#/chat')
            else clearChat(false)
          }}
          onLogOut={() => {
            setSettings(null)
            void onLogOut().catch(() => chat.setError('A1 could not log you out. Try again.'))
          }}
          onClose={() => setSettings(null)}
        />
      )}
    </div>
  )
}
