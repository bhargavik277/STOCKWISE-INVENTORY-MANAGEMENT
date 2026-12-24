import { useEffect, useRef } from 'react'
import { usePresence } from '../../hooks/usePresence.js'

// Controlled menu. Pass a trigger with aria-haspopup="menu" and aria-expanded.
export function Dropdown({
  open,
  onClose,
  trigger,
  children,
  align = 'right',
  className = '',
}) {
  const { mounted, closing } = usePresence(open, 160)
  const containerRef = useRef(null)
  const onCloseRef = useRef(onClose)

  useEffect(() => {
    onCloseRef.current = onClose
  }, [onClose])

  useEffect(() => {
    if (!open) return undefined

    const handlePointerDown = (event) => {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target)
      ) {
        onCloseRef.current?.()
      }
    }

    const handleKeyDown = (event) => {
      if (event.key === 'Escape') onCloseRef.current?.()
    }

    document.addEventListener('pointerdown', handlePointerDown)
    document.addEventListener('keydown', handleKeyDown)
    return () => {
      document.removeEventListener('pointerdown', handlePointerDown)
      document.removeEventListener('keydown', handleKeyDown)
    }
  }, [open])

  return (
    <div ref={containerRef} className={`relative inline-flex ${className}`}>
      {trigger}
      {mounted && (
        <div
          role="menu"
          className={`absolute top-full z-30 mt-2 min-w-48 rounded-xl border border-slate-200 bg-white p-1.5 shadow-card ${
            align === 'left' ? 'left-0' : 'right-0'
          } ${closing ? 'pointer-events-none dropdown-exit' : 'dropdown-enter'}`}
        >
          {children}
        </div>
      )}
    </div>
  )
}

export function DropdownItem({
  icon: Icon,
  children,
  onClick,
  tone = 'default',
  disabled = false,
  title,
}) {
  return (
    <button
      type="button"
      role="menuitem"
      onClick={onClick}
      disabled={disabled}
      title={title}
      className={`btn-motion flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm font-medium disabled:cursor-not-allowed disabled:opacity-40 ${
        tone === 'danger'
          ? 'text-rose-600 hover:bg-rose-50'
          : 'text-slate-700 hover:bg-slate-100 hover:text-navy-950'
      }`}
    >
      {Icon && <Icon className="size-4 shrink-0" />}
      {children}
    </button>
  )
}
