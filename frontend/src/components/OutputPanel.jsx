import { AlertTriangle, Ban, CheckCircle2, Terminal } from 'lucide-react'

function isCompileTimeLimit(text) {
  return /compilation time limit|compile time limit|compiler time limit/i.test(text || '')
}

function requestErrorTitle(message) {
  const m = (message || '').toLowerCase()
  if (m.includes('unavailable') || m.includes('503') || m.includes('failed to connect')) {
    return 'Execution Engine Unavailable'
  }
  if (m.includes('network') || m.includes('timeout') || m.includes('econnrefused')) {
    return 'Network Error'
  }
  if (m.includes('unsupported') || m.includes('invalid language') || m.includes('unknown runtime')) {
    return 'Invalid Runtime / Language'
  }
  return 'Request Error'
}

export default function OutputPanel({ result, errorMessage, isRunning }) {
  const hasCompile = Boolean(result?.compile_output)
  const hasRuntime = Boolean(result?.error)
  const hasStdout = Boolean(result?.output)
  const compileTimeout =
    isCompileTimeLimit(result?.compile_output) ||
    /compilation time limit/i.test(result?.status || '')
  const status = result?.status || (errorMessage ? 'Failed' : isRunning ? 'Running' : 'Idle')

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex items-center justify-between border-b border-[var(--color-line)] px-3 py-2">
        <h2 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-[var(--color-ink-muted)]">
          <Terminal className="h-3.5 w-3.5" />
          Output
        </h2>
        <StatusPill status={status} statusId={result?.status_id} error={Boolean(errorMessage)} />
      </div>

      <div className="min-h-0 flex-1 space-y-3 overflow-auto p-3">
        {isRunning && (
          <p className="muted text-sm">Executing against the backend…</p>
        )}

        {!isRunning && !result && !errorMessage && (
          <p className="muted text-sm">
            Run your code to see stdout, compile errors, and runtime messages here.
          </p>
        )}

        {errorMessage && (
          <Section
            title={requestErrorTitle(errorMessage)}
            tone="danger"
            icon={Ban}
            body={errorMessage}
          />
        )}

        {hasCompile && (
          <Section
            title={
              compileTimeout
                ? 'Compilation Time Limit Exceeded'
                : 'Compilation Error'
            }
            tone="warn"
            icon={AlertTriangle}
            body={
              compileTimeout
                ? `${result.compile_output}\n\n(This comes from the Judge0 sandbox CPU/time limit — not a FastAPI timeout. Check Judge0 workers/cgroup; do not disable isolation.)`
                : result.compile_output
            }
          />
        )}

        {hasRuntime && (
          <Section
            title="Runtime Error"
            tone="danger"
            icon={Ban}
            body={result.error}
          />
        )}

        {(hasStdout || (result && !hasCompile && !hasRuntime && !errorMessage)) && (
          <Section
            title="Standard Output"
            tone="ok"
            icon={CheckCircle2}
            body={result?.output || '(no output)'}
          />
        )}
      </div>
    </div>
  )
}

function StatusPill({ status, statusId, error }) {
  let tone = 'text-[var(--color-ink-muted)] border-[var(--color-line)]'
  if (error || statusId === 6 || statusId === 7 || statusId === 5) {
    tone = 'text-[var(--color-danger)] border-[color-mix(in_srgb,var(--color-danger)_35%,var(--color-line))]'
  } else if (statusId === 3) {
    tone = 'text-[var(--color-ok)] border-[color-mix(in_srgb,var(--color-ok)_35%,var(--color-line))]'
  }

  return (
    <span className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${tone}`}>
      {status}
    </span>
  )
}

function Section({ title, body, tone, icon: Icon }) {
  const tones = {
    ok: 'border-[color-mix(in_srgb,var(--color-ok)_30%,var(--color-line))]',
    warn: 'border-[color-mix(in_srgb,var(--color-warn)_30%,var(--color-line))]',
    danger: 'border-[color-mix(in_srgb,var(--color-danger)_30%,var(--color-line))]',
  }

  const iconTone = {
    ok: 'text-[var(--color-ok)]',
    warn: 'text-[var(--color-warn)]',
    danger: 'text-[var(--color-danger)]',
  }

  return (
    <section className={`rounded-lg border bg-[var(--color-panel-muted)] p-3 ${tones[tone]}`}>
      <div className={`mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide ${iconTone[tone]}`}>
        <Icon className="h-3.5 w-3.5" />
        {title}
      </div>
      <pre className="output-pre text-[var(--color-ink)]">{body}</pre>
    </section>
  )
}
