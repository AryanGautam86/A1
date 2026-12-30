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
