import { useCallback, useEffect, useRef, useState } from 'react'

// Fetch one API resource with abort handling and a request key.
// A new key starts a loading state. Old responses are ignored.
export function useApiResource(fetcher, key, { enabled = true } = {}) {
  const [attempt, setAttempt] = useState(0)
  const requestKey = `${key}|${attempt}`
  const [result, setResult] = useState({
    requestKey: null,
    data: null,
    error: null,
  })
  const fetcherRef = useRef(fetcher)

  useEffect(() => {
    fetcherRef.current = fetcher
  }, [fetcher])

  useEffect(() => {
    if (!enabled) return undefined

    const controller = new AbortController()
    Promise.resolve()
      .then(() => fetcherRef.current(controller.signal))
      .then((data) => {
        if (!controller.signal.aborted) {
          setResult({ requestKey, data, error: null })
        }
      })
      .catch((error) => {
        if (controller.signal.aborted || error?.name === 'AbortError') return
        setResult({ requestKey, data: null, error })
      })

    return () => controller.abort()
  }, [requestKey, enabled])

  const reload = useCallback(() => {
    setAttempt((current) => current + 1)
  }, [])

  if (!enabled) {
    return { data: null, loading: false, error: null, reload }
  }

  const isCurrent = result.requestKey === requestKey
  return {
    data: isCurrent ? result.data : null,
    loading: !isCurrent,
    error: isCurrent ? result.error : null,
    reload,
  }
}
