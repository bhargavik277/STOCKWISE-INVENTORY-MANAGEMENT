const numberFormatter = new Intl.NumberFormat('en-IN')
const currencyFormatter = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

export function formatNumber(value) {
  const number = Number(value)
  if (!Number.isFinite(number)) return '—'
  return numberFormatter.format(number)
}

export function formatCurrencyINR(value) {
  const number = Number(value)
  if (!Number.isFinite(number)) return '—'
  return currencyFormatter.format(number)
}

function parseUtcDay(value) {
  const parts = String(value || '').split('-').map(Number)
  if (parts.length !== 3 || parts.some((part) => !Number.isFinite(part))) {
    return null
  }
  return new Date(Date.UTC(parts[0], parts[1] - 1, parts[2]))
}

export function formatShortDate(value) {
  const date = parseUtcDay(value)
  if (!date) return String(value || '')
  return new Intl.DateTimeFormat('en-IN', {
    day: '2-digit',
    month: 'short',
    timeZone: 'UTC',
  }).format(date)
}

export function formatDayLabel(value) {
  const date = parseUtcDay(value)
  if (!date) return String(value || '')
  return new Intl.DateTimeFormat('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(date)
}

export function formatDateTime(value) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return new Intl.DateTimeFormat('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

export function formatDate(value) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return new Intl.DateTimeFormat('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  }).format(date)
}

export function getInitials(name, email) {
  const source = String(name || '').trim() || String(email || '').trim()
  if (!source) return '?'
  const parts = source.split(/[\s._@-]+/).filter(Boolean)
  const letters = parts.slice(0, 2).map((part) => part[0].toUpperCase())
  return letters.join('') || '?'
}

export function todayUtcDate() {
  return new Date().toISOString().slice(0, 10)
}

export function subtractUtcDays(dateString, days) {
  const date = parseUtcDay(dateString) || new Date()
  date.setUTCDate(date.getUTCDate() - days)
  return date.toISOString().slice(0, 10)
}
