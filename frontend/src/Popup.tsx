import { useEffect, useRef, useState, type CSSProperties, type MouseEvent, type ReactNode } from 'react'

const CLOSE_MS = 300

type Props = {
  label: string
  className?: string
  hover?: boolean // also opens when the cursor is on the button
  floating?: boolean // for a list that scrolls, which would cut the menu off
  onClose?: () => void
  button: ReactNode
  children: (close: () => void) => ReactNode
}

/** A button with a small menu. Works with the cursor, touch and the keyboard. */
export default function Popup({ label, className = '', hover = false, floating = false, onClose, button, children }: Props) {
  const [open, setOpen] = useState(false)
  const [place, setPlace] = useState<CSSProperties>()
  const area = useRef<HTMLDivElement>(null)
  const trigger = useRef<HTMLButtonElement>(null)
  const closing = useRef<ReturnType<typeof setTimeout>>(undefined)

  useEffect(() => {
    if (!open) return
    const outside = (event: PointerEvent) => {
      if (!area.current?.contains(event.target as Node)) setOpen(false)
    }
    const key = (event: KeyboardEvent) => {
      if (event.key !== 'Escape') return
      setOpen(false)
      trigger.current?.focus()
    }
    const scrolled = (event: Event) => {
      if (floating && !area.current?.contains(event.target as Node)) setOpen(false)
    }
    addEventListener('scroll', scrolled, true)
    addEventListener('pointerdown', outside)
    addEventListener('keydown', key)
    return () => {
      removeEventListener('scroll', scrolled, true)
      removeEventListener('pointerdown', outside)
      removeEventListener('keydown', key)
    }
  }, [open, floating])

  const wasOpen = useRef(false)
  useEffect(() => {
    if (wasOpen.current && !open) onClose?.()
    wasOpen.current = open
  }, [open, onClose])

  useEffect(() => () => clearTimeout(closing.current), [])

  function enter() {
    clearTimeout(closing.current)
    setOpen(true)
  }

  // A short wait, so that the menu does not vanish when the cursor slips off it.
  function leave() {
    clearTimeout(closing.current)
    closing.current = setTimeout(() => setOpen(false), CLOSE_MS)
  }

  function press(event: MouseEvent) {
    // The cursor has already opened the menu, so a mouse click must not close it.
    const mouse = hover && (event.nativeEvent as PointerEvent).pointerType === 'mouse'
    if (floating) {
      const box = event.currentTarget.getBoundingClientRect()
      const below = innerHeight - box.bottom > 190
      setPlace({
        position: 'fixed',
        left: Math.max(8, Math.min(box.left, innerWidth - 250)),
        ...(below ? { top: box.bottom } : { top: 'auto', bottom: innerHeight - box.top + 4 }),
      })
    }
    setOpen((now) => mouse || !now)
  }

  return (
    <div
      ref={area}
      className={`popup ${className}`}
      onPointerEnter={(event) => hover && event.pointerType === 'mouse' && enter()}
      onPointerLeave={(event) => hover && event.pointerType === 'mouse' && leave()}
      onBlur={(event) => {
        // Tab has left the menu. A click on empty space has no new target.
        if (event.relatedTarget && !area.current?.contains(event.relatedTarget)) setOpen(false)
      }}
    >
      <button
        ref={trigger} type="button" className="popup-button"
        aria-label={label} aria-expanded={open} title={hover ? undefined : label} onClick={press}
      >
        {button}
      </button>
      {open && <div className="popup-panel" style={place} role="group" aria-label={label}>{children(() => setOpen(false))}</div>}
    </div>
  )
}
