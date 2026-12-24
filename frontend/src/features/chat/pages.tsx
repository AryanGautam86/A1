import type { ReactNode } from 'react'
import { ActivityIcon, AdminIcon, FilesIcon, MemoryIcon, PlugIcon, RagIcon } from '../../Icons'

export type Page = 'chat' | 'files' | 'memory' | 'rag' | 'connections' | 'overview' | 'admin'

// `sidebar: false`: a page that opens from an account menu, not from the sidebar.
// The admin panel opens from the account corner of the choose page and voice mode.
// `admin`: shown only to admins (the server refuses everyone else anyway).
export const PAGES: { page: Page; label: string; icon: ReactNode; sidebar?: false; admin?: true }[] = [
  { page: 'files', label: 'Files', icon: <FilesIcon /> },
  { page: 'memory', label: 'Memory', icon: <MemoryIcon /> },
  { page: 'rag', label: 'Agentic RAG', icon: <RagIcon /> },
  { page: 'connections', label: 'Connections', icon: <PlugIcon />, sidebar: false },
  { page: 'overview', label: 'Agents and activity', icon: <ActivityIcon /> },
  { page: 'admin', label: 'Admin panel', icon: <AdminIcon />, admin: true, sidebar: false },
]
