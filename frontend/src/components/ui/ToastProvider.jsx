import { CircleAlert, CircleCheck, Info, X } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { ToastContext } from './toastContext.js'

const tones = {
  success: {
    icon: CircleCheck,
    wrap: 'bg-emerald-50 text-emerald-600',
  },
  error: {
    icon: CircleAlert,
    wrap: 'bg-rose-50 text-rose-600',
  },
  info: {
    icon: Info,
    wrap: 'bg-indigo-50 text-indigo-600',
  },
}

function ToastCard({ toast, onDismiss }) {
  const tone = tones[toast.tone] || tones.info
  const Icon = tone.icon

  return (
    <div
      role={toast.tone === 'error' ? 'alert' : 'status'}
      className={`pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-card ${
        toast.leaving ? 'toast-exit' : 'toast-enter'
      }`}
    >
      <span
        className={`grid size-8 shrink-0 place-items-center rounded-lg ${tone.wrap}`}
      >
        <Icon className="size-[18px]" />
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-sm font-semibold text-navy-950">{toast.title}</p>
        {toast.message && (
          <p className="mt-0.5 text-sm leading-relaxed text-slate-600">
            {toast.message}
          </p>
        )}
      </div>
      <button
        type="button"
        onClick={() => onDismiss(toast.id)}
        className="btn-motion grid size-7 shrink-0 place-items-center rounded-lg text-slate-400 hover:bg-slate-100 hover:text-navy-950"
        aria-label="Dismiss notification"
      >
        <X className="size-4" />
      </button>
    </div>
  )
}

export default function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([])
  const timersRef = useRef(new Map())

  useEffect(
    () => () => {
      timersRef.current.forEach((timer) => window.clearTimeout(timer))
      timersRef.current.clear()
    },
    [],
  )

  const remove = useCallback((id) => {
    setToasts((current) => current.filter((toast) => toast.id !== id))
    timersRef.current.delete(id)
  }, [])

  const dismiss = useCallback(
    (id) => {
      setToasts((current) =>
        current.map((toast) =>
          toast.id === id ? { ...toast, leaving: true } : toast,
        ),
      )
      const existing = timersRef.current.get(id)
      if (existing) window.clearTimeout(existing)
      const timer = window.setTimeout(() => remove(id), 200)
      timersRef.current.set(id, timer)
    },
    [remove],
  )

  const push = useCallback(
    (toast) => {
      const id =
        typeof crypto !== 'undefined' && crypto.randomUUID
          ? crypto.randomUUID()
          : `${Date.now()}-${Math.random()}`
      const entry = {
        id,
        tone: toast.tone || 'info',
        title: toast.title || 'Notice',
        message: toast.message || '',
      }
      setToasts((current) => [...current, entry])

      const duration = toast.duration ?? 3600
      if (duration > 0) {
        const timer = window.setTimeout(() => dismiss(id), duration)
        timersRef.current.set(id, timer)
      }
      return id
    },
    [dismiss],
  )

  const value = useMemo(() => ({ toast: push, dismiss }), [push, dismiss])

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div
        className="pointer-events-none fixed inset-x-0 bottom-0 z-50 flex flex-col items-end gap-3 p-4 sm:p-6"
        aria-live="polite"
      >
        {toasts.map((toast) => (
          <ToastCard key={toast.id} toast={toast} onDismiss={dismiss} />
        ))}
      </div>
    </ToastContext.Provider>
  )
}
