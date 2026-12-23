const line = {
  viewBox: '0 0 24 24',
  width: 20,
  height: 20,
  fill: 'none',
  stroke: 'currentColor',
  strokeWidth: 2,
  strokeLinecap: 'round',
  strokeLinejoin: 'round',
  'aria-hidden': true,
} as const

export const PlusIcon = () => <svg {...line}><path d="M12 5v14M5 12h14" /></svg>

export const MicIcon = () => (
  <svg {...line}>
    <rect x="9" y="3" width="6" height="11" rx="3" />
    <path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
  </svg>
)

export const SendIcon = () => <svg {...line}><path d="M12 19V5M6 11l6-6 6 6" /></svg>

export const StopIcon = () => (
  <svg {...line} fill="currentColor"><rect x="7" y="7" width="10" height="10" rx="1.5" /></svg>
)

export const VoiceIcon = () => <svg {...line}><path d="M4 10v4M8 7v10M12 4v16M16 7v10M20 10v4" /></svg>

export const CheckIcon = () => <svg {...line}><path d="m5 12 5 5 9-10" /></svg>

export const SearchIcon = () => (
  <svg {...line}><circle cx="11" cy="11" r="7" /><path d="m20 20-4-4" /></svg>
)

export const SidebarIcon = () => (
  <svg {...line}><rect x="3" y="4" width="18" height="16" rx="3" /><path d="M9 4v16" /></svg>
)

export const NewChatIcon = () => (
  <svg {...line}>
    <path d="M12 4H7a3 3 0 0 0-3 3v10a3 3 0 0 0 3 3h10a3 3 0 0 0 3-3v-5" />
    <path d="M18.5 3.5a1.8 1.8 0 0 1 2.5 2.5L13 14l-3.5 1 1-3.5z" />
  </svg>
)

export const FilesIcon = () => (
  <svg {...line}><path d="M3 18V6a2 2 0 0 1 2-2h4l2 3h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" /></svg>
)

export const MemoryIcon = () => <svg {...line}><path d="M6 4h12v17l-6-4-6 4z" /></svg>

export const PlugIcon = () => (
  <svg {...line}><path d="M9 3v5M15 3v5M6 8h12v3a6 6 0 0 1-12 0zM12 17v4" /></svg>
)

export const ActivityIcon = () => <svg {...line}><path d="M3 12h4l3-8 4 16 3-8h4" /></svg>

/** A shield: the admin dashboard. */
export const AdminIcon = () => (
  <svg {...line}><path d="M12 3 5 6v5c0 4.5 3 8.3 7 10 4-1.7 7-5.5 7-10V6z" /><path d="M9 12l2 2 4-4" /></svg>
)

/** A document and a magnifier: an agent that searches your own files. */
export const RagIcon = () => (
  <svg {...line}><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h4M14 3v5h5M19 8v3" /><circle cx="16.5" cy="16.5" r="3" /><path d="m21 21-2.4-2.4" /></svg>
)

export const PrivateIcon = () => (
  <svg {...line}>
    <path d="M3 11h18M6 11l1.5-6h9L18 11" />
    <circle cx="7" cy="16.5" r="3" /><circle cx="17" cy="16.5" r="3" /><path d="M10 16.5h4" />
  </svg>
)

export const DotsIcon = () => (
  <svg {...line} strokeWidth={3}><path d="M5 12h.01M12 12h.01M19 12h.01" /></svg>
)
