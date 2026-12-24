import { getStockStatus } from './productHelpers.js'

export default function ProductStatusBadge({ product }) {
  const status = getStockStatus(product)
  return (
    <span
      className={`inline-flex items-center gap-1.5 text-xs font-medium ${status.textClass}`}
    >
      <span
        className={`size-1.5 rounded-full ${status.dotClass}`}
        aria-hidden="true"
      />
      {status.label}
    </span>
  )
}
