import { visit } from './visit'

export type Message = { kind: 'message'; role: 'user' | 'assistant'; text: string }

export type ToolStatus =
  | 'pending' | 'executing' | 'executed' | 'failed' | 'unknown' | 'rejected' | 'expired' | 'blocked'

export type ToolCard = {
  kind: 'tool'
  id: string
  conversation_id: string
  tool: string
  asked_agent: string | null
  risk: number
  status: ToolStatus
  error: string | null
  approval_id: string | null
  preview: { title: string; fields: { key: string; label: string; value: string; fixed?: boolean; hidden?: boolean }[] } | null
  expires_at: string | null
}

export type Artifact = {
  kind: 'artifact'
  id: string
  conversation_id: string
  type: string
  title: string
  data: unknown
}

export type ChatItem = Message | ToolCard | Artifact

export type ChatTitle = { id: string; title: string }


export type Memory = {
  id: string
  kind: string
  content: string
  at: string
  expires_at: string | null
}

export type DataFile = {
  id: string
  name: string
  size: number
  at: string
  type: 'table' | 'pdf'
  pages?: number
  notes?: string[]
  tables?: {
    name: string
    sheet: string
    rows: number
    notes: string[]
    columns: { name: string; label: string; type: string; missing: number; detail: string }[]
  }[]
}

export type GoogleConnection = {
  configured: boolean
  status: 'none' | 'active' | 'expired'
  email: string | null
  missing: string[]
}

export type FigmaConnection = { status: 'none' | 'active' | 'expired'; name: string | null }

export type AppConnection = {
  id: string
  title: string
  about: string
  host: string
  on: boolean
  ready: boolean
}

export type LaptopConnection = {
  linked: boolean
  name: string | null
  online: boolean
  apps: { name: string; access: 'open_only' | 'control' }[]
  controlling: string[]
}

export type Connections = {
  google: GoogleConnection
  figma: FigmaConnection
  mcp: AppConnection[]
  laptop: LaptopConnection
}

export type Activity = {
  id: number
  actor: string
  action: string
  tool: string | null
  via: string | null
  at: string
}

export type Health = {
  database: 'ready' | 'needs_migration' | 'not_connected' | 'error'
  ai: 'ready' | 'not_connected'
  agents: { name: string; description: string; enabled: boolean; built: boolean; connected: boolean }[]
}

export const LOGIN_ENDED = 'a1-login-ended'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init)
  if (!response.ok) {
    // The login ended. App.tsx shows the first page again.
    if (response.status === 401 && !path.startsWith('/api/login')) dispatchEvent(new Event(LOGIN_ENDED))
    const body = await response.json().catch(() => null)
    throw new Error(
      typeof body?.detail === 'string' ? body.detail
      : response.status === 422 ? 'Please check what you typed.'
      : 'The backend is not responding.',
    )
  }
  return response.status === 204 ? (undefined as T) : response.json()
}

export type User = { id: string; name: string; email: string; is_admin?: boolean; picture?: boolean }

// by_email: a forgotten password sends an email. old_login: A1 was used here before accounts.
export type Login = { user: User | null; by_email: boolean; old_login: boolean }

const sendLogin = <T = { user: User }>(method: string, path: string, body: object) =>
  request<T>(`/api/login${path}`, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })

export const getLogin = () => request<Login>('/api/login')

/** With email sending, the answer is { confirm: true }: a code was sent to the email first. */
export const signUp = (name: string, email: string, password: string) =>
  sendLogin<{ user: User } | { confirm: true }>('POST', '/new', { name, email, password, ...visit() })

export const confirmSignUp = (email: string, code: string) =>
  sendLogin('PUT', '/new', { email, code, ...visit() })

export const logIn = (email: string, password: string) => sendLogin('POST', '', { email, password, ...visit() })

export const startReset = (email: string) => sendLogin<void>('POST', '/reset', { email })

export const finishReset = (email: string, code: string, password: string) =>
  sendLogin('PUT', '/reset', { email, code, password })

export const logOut = () => request<void>('/api/login', { method: 'DELETE' })

export const getHealth = () => request<Health>('/api/health')

export const getConversation = (id: string) => request<ChatItem[]>(`/api/conversations/${id}`)

/** Normal chats, or the chats of the Agentic RAG page. */
export const getChats = (kind: 'chat' | 'rag' = 'chat') =>
  request<ChatTitle[]>(kind === 'rag' ? '/api/conversations?kind=rag' : '/api/conversations')

export const renameChat = (id: string, title: string) =>
  request<ChatTitle>(`/api/conversations/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title }),
  })

export const deleteChat = (id: string) =>
  request<void>(`/api/conversations/${id}`, { method: 'DELETE' })

export const getActivity = (signal: AbortSignal) => request<Activity[]>('/api/activity', { signal })

export const getMemories = () => request<Memory[]>('/api/memories')

export const editMemory = (id: string, content: string) =>
  request<void>(`/api/memories/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ content }),
  })

export const deleteMemory = (id: string) =>
  request<void>(`/api/memories/${id}`, { method: 'DELETE' })

export type Usage = { calls: number; tokens: number; usd: number; max_calls: number; max_usd: number }

export const getUsage = () => request<Usage>('/api/usage')

export const switchAgent = (name: string, on: boolean) => put(`/api/agents/${name}`, { on })

export const getFiles = () => request<DataFile[]>('/api/files')

export const uploadFile = (file: File) =>
  request<DataFile>(`/api/files?name=${encodeURIComponent(file.name)}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/octet-stream' },
    body: file,
  })

export const deleteFile = (id: string) => request<void>(`/api/files/${id}`, { method: 'DELETE' })

export const getConnections = () => request<Connections>('/api/connections')

export const startGoogle = () =>
  request<{ url: string }>('/api/connections/google/start', { method: 'POST' })

export const disconnectGoogle = () =>
  request<{ revoked: boolean }>('/api/connections/google', { method: 'DELETE' })

const put = (path: string, body: object) =>
  request<void>(path, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })

export const connectFigma = (token: string) => put('/api/connections/figma', { token })

export const disconnectFigma = () => request<void>('/api/connections/figma', { method: 'DELETE' })

export const switchApp = (id: string, on: boolean) => put(`/api/connections/mcp/${id}`, { on })

export const newLaptopCode = () =>
  request<{ code: string }>('/api/devices/code', { method: 'POST' })

export const unlinkLaptop = () => request<void>('/api/devices', { method: 'DELETE' })

export const transcribe = (audio: Blob) =>
  request<{ text: string }>('/api/voice/transcribe', {
    method: 'POST',
    headers: { 'Content-Type': audio.type },
    body: audio,
  })

/** Apps mode: where apps open ("here": this computer), and which apps there are. */
export type AppList = { where: 'here' | 'laptop' | 'offline' | 'none'; name: string | null; apps: string[] }

export const getApps = () => request<AppList>('/api/apps')

export const openApp = (name: string) =>
  request<{ text: string }>('/api/apps/open', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name }),
  })

/** Privacy and security: a new password. The person's other devices are logged out. */
export const changePassword = (current: string, password: string) =>
  request<{ user: User }>('/api/login/password', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ current, password }),
  })

/** May A1 control the browser's tabs and windows on this computer? null: never asked. */
export type Permission = { here: boolean; computer_control: boolean | null }

export const getPermission = () => request<Permission>('/api/apps/permission')

export const setPermission = (computer_control: boolean) =>
  request<Permission>('/api/apps/permission', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ computer_control }),
  })

/** How full the memory is: saved facts, and the room shown on the Memory page. */
export const getMemoryCount = () => request<{ count: number; room: number }>('/api/memories/count')

// ---------- Platform mode ----------

export type CodeLanguage = 'python' | 'javascript' | 'cpp' | 'c'
export type EventKind = 'coding' | 'assessment' | 'quiz' | 'quant' | 'hackathon'
export type Sample = { input: string; output: string }

/** A question as its organizer writes it, with the answers and hidden tests. */
export type QuestionSpec =
  | { kind: 'choice'; title: string; body: string; points: number; options: string[]; correct: number[]; multiple: boolean; minus: number }
  | { kind: 'answer'; title: string; body: string; points: number; accepted: string[]; number: boolean; tolerance: number; minus: number }
  | { kind: 'code'; title: string; body: string; points: number; samples: Sample[]; tests: Sample[]; languages: CodeLanguage[]; starter: Partial<Record<CodeLanguage, string>>; seconds: number }
  | { kind: 'task'; title: string; body: string; points: number }

export type EventDetails = {
  kind: EventKind; title: string; about: string; starts_at: string; ends_at: string
  minutes: number | null; listed: boolean; results: 'now' | 'end'; proctoring: Proctoring
}

/** Which checks an event uses. All off unless the organizer turns them on. */
export type Proctoring = { camera: boolean; microphone: boolean; screen: boolean }

export type EventCard = {
  id: string; kind: EventKind; title: string; starts_at: string; ends_at: string; minutes: number | null
  listed: boolean; mine: boolean; organizer: string; questions: number; people: number; joined: boolean
}

export type EventView = EventDetails & {
  id: string; organizer: string; mine: boolean; now: string; questions: number; points: number
  me: { started_at: string; finished_at: string | null; deadline: string } | null
  spec?: QuestionSpec[]; question_ids?: string[]; started?: number
}

export type SavedAnswer = { picked?: number[]; text?: string; language?: CodeLanguage; code?: string }

/** A question as the people taking it see it: no answers, and hidden tests without outputs. */
export type PaperQuestion = {
  id: string; kind: QuestionSpec['kind']; title: string; body: string; points: number
  options?: string[]; multiple?: boolean; minus?: number; number?: boolean
  samples?: Sample[]; inputs?: string[]; languages?: CodeLanguage[]
  starter?: Partial<Record<CodeLanguage, string>>; seconds?: number
  answer?: SavedAnswer; tries?: number; verdict?: string; score?: number | null
}

export type Paper = { deadline: string; now: string; finished: boolean; show_marks: boolean; questions: PaperQuestion[]; proctoring?: Proctoring }
export type Marked = { saved: true; score?: number | null; verdict?: string; note?: string }

export type BoardLine = { rank: number; name: string; score: number; answered: number; seconds: number | null; me: boolean; id?: string; flags?: number; photos?: number }
export type Results =
  | { shown: false; reason: string; ends_at: string }
  | {
      shown: true; board: BoardLine[]; proctored?: boolean
      answers?: { question: string; person: string; answer: SavedAnswer; score: number | null; verdict: string; tries: number; answered_at: string }[]
    }

/** Like request, but a form that does not fit says what is wrong, as the server put it. */
async function sendForm<T>(path: string, method: string, body?: object): Promise<T> {
  const response = await fetch(path, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  })
  if (response.status === 422) {
    const found = await response.json().catch(() => null)
    const first = Array.isArray(found?.detail) ? found.detail[0] : null
    const where = first?.loc?.includes('questions') ? ` (question ${Number(first.loc[first.loc.indexOf('questions') + 1]) + 1})` : ''
    throw new Error(first?.msg ? `${String(first.msg).replace(/^Value error, /, '')}${where}` : 'Please check what you typed.')
  }
  if (!response.ok) {
    if (response.status === 401) dispatchEvent(new Event(LOGIN_ENDED))
    const found = await response.json().catch(() => null)
    throw new Error(typeof found?.detail === 'string' ? found.detail : 'The backend is not responding.')
  }
  return response.status === 204 ? (undefined as T) : response.json()
}

const events = '/api/platform/events'
export const listEvents = () => request<{ now: string; events: EventCard[] }>(events)
export const getEvent = (id: string) => request<EventView>(`${events}/${id}`)
export const createEvent = (event: EventDetails & { questions: QuestionSpec[] }) =>
  sendForm<{ id: string }>(events, 'POST', event)
export const changeEvent = (id: string, event: EventDetails & { questions: QuestionSpec[] }) =>
  sendForm<void>(`${events}/${id}`, 'PUT', event)
export const deleteEvent = (id: string) => sendForm<void>(`${events}/${id}`, 'DELETE')
export const startEvent = (id: string) => sendForm<Paper>(`${events}/${id}/start`, 'POST')
export const getPaper = (id: string) => request<Paper>(`${events}/${id}/paper`)
export const sendAnswer = (id: string, question: string, answer: SavedAnswer & { outputs?: string[] }) =>
  sendForm<Marked>(`${events}/${id}/answers/${question}`, 'POST', answer)
export const finishEvent = (id: string) => sendForm<void>(`${events}/${id}/finish`, 'POST')
export const getResults = (id: string) => request<Results>(`${events}/${id}/results`)
export const giveMarks = (id: string, question: string, person: string, score: number) =>
  sendForm<void>(`${events}/${id}/marks/${question}`, 'PUT', { person, score })

export type PracticeItem = { slug: string; title: string; difficulty: 'easy' | 'medium' | 'hard'; topics: string[]; patterns: string[]; status: 'new' | 'tried' | 'solved' }
export type Pattern = { key: string; family: string; name: string; when: string }
export type PracticeProblem = PaperQuestion & { difficulty: PracticeItem['difficulty']; topics: string[]; patterns: string[]; solved?: boolean }
export const listPractice = () => request<{ problems: PracticeItem[]; topics: Record<string, string>; patterns: Pattern[] }>('/api/platform/practice')
export const getPractice = (slug: string) => request<PracticeProblem>(`/api/platform/practice/${slug}`)
export const sendPractice = (slug: string, answer: SavedAnswer & { outputs?: string[] }) =>
  sendForm<Marked>(`/api/platform/practice/${slug}`, 'POST', answer)

export type FlagKind = 'left_page' | 'back_on_page' | 'left_window' | 'left_fullscreen' | 'pasted' | 'camera_off' | 'microphone_off' | 'loud'
export type ProctorLog = { started_at: string | null; flags: { kind: FlagKind; detail: string; at: string }[]; photos: { id: number; at: string }[] }
export const sendFlag = (id: string, kind: FlagKind, detail = '') =>
  fetch(`/api/platform/events/${id}/proctor/flag`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ kind, detail }), keepalive: true,
  }).then(() => undefined, () => undefined)
export const sendPhoto = (id: string, photo: Blob) =>
  fetch(`/api/platform/events/${id}/proctor/photo`, { method: 'POST', headers: { 'Content-Type': 'image/jpeg' }, body: photo })
    .then(() => undefined, () => undefined)
export const getProctorLog = (id: string, person: string) => request<ProctorLog>(`/api/platform/events/${id}/proctor/${person}`)
export const photoAddress = (id: string, photo: number) => `/api/platform/events/${id}/photos/${photo}`

export type GeneratedQuestion = QuestionSpec & { solution?: { language: 'python'; code: string } }
export const generateQuestions = (ask: {
  topic: string; kinds: ('choice' | 'answer' | 'code')[]; count: number; difficulty: 'easy' | 'medium' | 'hard' | 'mixed'; event_kind: EventKind
}) => sendForm<{ questions: GeneratedQuestion[]; asked: number; problem: string | null }>('/api/platform/generate', 'POST', ask)
