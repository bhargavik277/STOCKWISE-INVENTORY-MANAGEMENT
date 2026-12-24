import { useId, useState } from 'react'
import { subtractUtcDays, todayUtcDate } from '../../lib/format.js'

// Working date-range control for GET /dashboard/stock-movements.
// It sends start_date and end_date to the API. Empty dates mean the API
// default range (the last 30 UTC days).
function DateRangeFilter({ startDate = '', endDate = '', onApply, busy = false }) {
  const startId = useId()
  const endId = useId()
  const [draftStart, setDraftStart] = useState(startDate)
  const [draftEnd, setDraftEnd] = useState(endDate)
  const [error, setError] = useState('')

  const apply = (start, end) => {
    if (start && end && start > end) {
      setError('Start date must be on or before end date.')
      return
    }
    setError('')
    onApply({
      startDate: start || undefined,
      endDate: end || undefined,
    })
  }

  const applyLastDays = (days) => {
    const end = todayUtcDate()
    const start = subtractUtcDays(end, days - 1)
    setDraftStart(start)
    setDraftEnd(end)
    apply(start, end)
  }

  const inputClass =
    'rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-sm text-navy-950 transition focus:border-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/20'
  const quickButtonClass =
    'btn-motion rounded-lg px-3 py-1.5 text-sm font-medium text-slate-600 hover:bg-slate-100 hover:text-navy-950 disabled:cursor-not-allowed disabled:opacity-50'

  return (
    <div>
      <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-end">
        <div className="flex flex-col gap-1">
          <label htmlFor={startId} className="text-xs font-medium text-slate-500">
            From
          </label>
          <input
            id={startId}
            type="date"
            value={draftStart}
            onChange={(event) => setDraftStart(event.target.value)}
            className={inputClass}
          />
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor={endId} className="text-xs font-medium text-slate-500">
            To
          </label>
          <input
            id={endId}
            type="date"
            value={draftEnd}
            onChange={(event) => setDraftEnd(event.target.value)}
            className={inputClass}
          />
        </div>
        <button
          type="button"
          onClick={() => apply(draftStart, draftEnd)}
          disabled={busy}
          className="btn-motion rounded-lg bg-indigo-600 px-3.5 py-1.5 text-sm font-semibold text-white shadow-sm shadow-indigo-600/20 hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-60"
        >
          Apply
        </button>
        <div className="flex flex-wrap items-center gap-1 sm:ml-1">
          <button
            type="button"
            onClick={() => applyLastDays(7)}
            disabled={busy}
            className={quickButtonClass}
          >
            Last 7 days
          </button>
          <button
            type="button"
            onClick={() => applyLastDays(30)}
            disabled={busy}
            className={quickButtonClass}
          >
            Last 30 days
          </button>
          <button
            type="button"
            onClick={() => {
              setDraftStart('')
              setDraftEnd('')
              apply('', '')
            }}
            disabled={busy}
            className={quickButtonClass}
          >
            Reset
          </button>
        </div>
      </div>
      {error ? (
        <p role="alert" className="mt-2 text-xs text-rose-600">
          {error}
        </p>
      ) : (
        <p className="mt-2 text-xs text-slate-400">
          Leave both dates empty for the last 30 UTC days. The end date is
          inclusive.
        </p>
      )}
    </div>
  )
}

export default DateRangeFilter
