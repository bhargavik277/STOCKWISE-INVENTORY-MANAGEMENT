export function Skeleton({ className = '' }) {
  return (
    <span
      aria-hidden="true"
      className={`skeleton block rounded-md ${className}`}
    />
  )
}
