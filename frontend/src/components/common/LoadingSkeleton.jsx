export default function LoadingSkeleton({ className = '' }) {
  return (
    <div
      className={`animate-pulse rounded-xl bg-[var(--panel-2)] ${className}`}
      aria-hidden="true"
    />
  )
}
