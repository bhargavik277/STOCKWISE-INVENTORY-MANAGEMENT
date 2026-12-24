import { useEffect, useRef, useState } from 'react'
import { useReducedMotion } from './useReducedMotion.js'

function easeOutCubic(progress) {
  return 1 - Math.pow(1 - progress, 3)
}

// Animate a real numeric value from its current display to the target.
// When reduced motion is on, the final value is shown at once.
export function useCountUp(target, { duration = 800, enabled = true } = {}) {
  const reducedMotion = useReducedMotion()
  const [value, setValue] = useState(0)
  const frameRef = useRef(0)
  const fromRef = useRef(0)

  useEffect(() => {
    cancelAnimationFrame(frameRef.current)

    if (!enabled) {
      fromRef.current = 0
      return undefined
    }

    if (reducedMotion) {
      fromRef.current = target
      return undefined
    }

    const from = fromRef.current
    const start = performance.now()

    const tick = (now) => {
      const progress = Math.min((now - start) / duration, 1)
      const next = from + (target - from) * easeOutCubic(progress)
      fromRef.current = next
      setValue(next)
      if (progress < 1) {
        frameRef.current = requestAnimationFrame(tick)
      }
    }

    frameRef.current = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frameRef.current)
  }, [target, duration, enabled, reducedMotion])

  if (!enabled) return 0
  if (reducedMotion) return Math.round(target)
  return Math.round(value)
}
