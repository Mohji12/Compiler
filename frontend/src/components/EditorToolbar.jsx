import {
  Copy,
  Download,
  Eraser,
  LoaderCircle,
  Maximize2,
  Minimize2,
  Package,
  Play,
  RotateCcw,
  Type,
} from 'lucide-react'

export default function EditorToolbar({
  onRun,
  onCopy,
  onReset,
  onDownload,
  onClearOutput,
  onToggleFullscreen,
  onOpenPackages,
  showPackages = false,
  showRuntime = false,
  runtimeId = 'python-standard',
  runtimes = [],
  onRuntimeChange,
  isFullscreen,
  isRunning,
  fontSize,
  onFontSizeChange,
  canRun,
}) {
  return (
    <div className="flex shrink-0 flex-wrap items-center gap-2 border-b border-[var(--color-line)] bg-[var(--color-panel-muted)] px-3 py-2">
      <button
        type="button"
        onClick={onRun}
        disabled={!canRun || isRunning}
        className="inline-flex items-center gap-2 rounded-lg bg-[var(--color-accent)] px-3 py-2 text-sm font-semibold text-[#042f2a] transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-60 dark:text-[#042f2a]"
      >
        {isRunning ? (
          <LoaderCircle className="h-4 w-4 spin-slow" />
        ) : (
          <Play className="h-4 w-4 fill-current" />
        )}
        {isRunning ? 'Running…' : 'Run Code'}
      </button>

      {showRuntime && (
        <label className="inline-flex items-center gap-2 rounded-lg border border-[var(--color-line)] bg-[var(--color-panel)] px-2 py-1.5 text-xs">
          <span className="text-[var(--color-ink-muted)]">Runtime</span>
          <select
            value={runtimeId}
            disabled={isRunning}
            onChange={(e) => onRuntimeChange?.(e.target.value)}
            className="max-w-[11rem] rounded-md border-0 bg-transparent text-sm outline-none"
            title="Python Standard = Judge0; Python Enhanced = approved packages"
          >
            {(runtimes.length
              ? runtimes
              : [
                  {
                    id: 'python-standard',
                    name: 'Python Standard',
                    available: false,
                  },
                  {
                    id: 'python-enhanced',
                    name: 'Python Enhanced',
                    available: false,
                  },
                ]
            ).map((rt) => (
              <option key={rt.id} value={rt.id} disabled={rt.available === false}>
                {rt.name || rt.id}
                {rt.python_version ? ` · ${rt.python_version}` : ''}
                {rt.available === false ? ' (unavailable)' : ''}
              </option>
            ))}
          </select>
        </label>
      )}

      <div className="hidden h-6 w-px bg-[var(--color-line)] sm:block" />

      <ToolbarButton icon={Copy} label="Copy" onClick={onCopy} title="Copy code" />
      <ToolbarButton icon={RotateCcw} label="Reset" onClick={onReset} title="Reset to template" />
      <ToolbarButton icon={Download} label="Download" onClick={onDownload} title="Download source" />
      <ToolbarButton icon={Eraser} label="Clear" onClick={onClearOutput} title="Clear output" />
      {showPackages && (
        <ToolbarButton
          icon={Package}
          label="Packages"
          onClick={onOpenPackages}
          title="Manage Python packages"
        />
      )}
      <ToolbarButton
        icon={isFullscreen ? Minimize2 : Maximize2}
        label={isFullscreen ? 'Exit' : 'Full'}
        onClick={onToggleFullscreen}
        title={isFullscreen ? 'Exit fullscreen' : 'Fullscreen editor'}
      />

      <div className="ml-auto flex items-center gap-2 rounded-lg border border-[var(--color-line)] bg-[var(--color-panel)] px-2 py-1.5">
        <Type className="h-3.5 w-3.5 text-[var(--color-ink-muted)]" />
        <label className="muted text-xs" htmlFor="font-size">
          Font
        </label>
        <input
          id="font-size"
          type="range"
          min="12"
          max="22"
          step="1"
          value={fontSize}
          onChange={(event) => onFontSizeChange(Number(event.target.value))}
          className="w-20 accent-[var(--color-accent)]"
        />
        <span className="w-8 text-right font-mono text-xs">{fontSize}</span>
      </div>
    </div>
  )
}

function ToolbarButton({ icon: Icon, label, onClick, title }) {
  return (
    <button
      type="button"
      onClick={onClick}
      title={title}
      className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--color-line)] bg-[var(--color-panel)] px-2.5 py-1.5 text-xs text-[var(--color-ink)] transition hover:border-[var(--color-accent)]"
    >
      <Icon className="h-3.5 w-3.5" />
      <span className="hidden md:inline">{label}</span>
    </button>
  )
}
