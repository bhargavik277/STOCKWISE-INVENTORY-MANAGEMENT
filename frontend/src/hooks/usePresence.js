import { useEffect, useState } from 'react'

// Keep a closing element in the DOM long enough to play its exit motion.
export function usePresence(open, duration = 200) {
  const [mounted, setMounted] = useState(open)

  if (open && !mounted) {
    setMounted(true)
  }

  useEffect(() => {
    if (open) return undefined

    const timer = window.setTimeout(() => setMounted(false), duration)
    return () => window.clearTimeout(timer)
  }, [open, duration])

  return { mounted, closing: mounted && !open }
}
