export default function Button({
  children,
  variant = 'primary',
  size = 'md',
  className = '',
  loading = false,
  disabled = false,
  type = 'button',
  ...props
}) {
  const variants = {
    primary:
      'bg-[var(--accent)] text-[#042f2e] hover:bg-[var(--accent-hover)] disabled:opacity-60',
    secondary:
      'bg-[var(--panel-2)] text-[var(--text)] border border-[var(--border)] hover:border-[var(--accent)]',
    danger:
      'bg-rose-500/15 text-rose-300 border border-rose-500/30 hover:bg-rose-500/25',
    ghost: 'bg-transparent text-[var(--muted)] hover:text-[var(--text)] hover:bg-[var(--panel-2)]',
  }
  const sizes = {
    sm: 'h-8 px-3 text-xs',
    md: 'h-10 px-4 text-sm',
    lg: 'h-11 px-5 text-sm',
  }

  return (
    <button
      type={type}
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center gap-2 rounded-lg font-semibold transition disabled:cursor-not-allowed ${variants[variant]} ${sizes[size]} ${className}`}
      {...props}
    >
      {loading && (
        <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-current border-r-transparent" />
      )}
      {children}
    </button>
  )
}
