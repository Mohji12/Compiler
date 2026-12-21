import { Copy, Plus } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import Button from '../../components/common/Button'
import EmptyState from '../../components/common/EmptyState'
import LoadingSkeleton from '../../components/common/LoadingSkeleton'
import Modal from '../../components/common/Modal'
import { useToast } from '../../context/ToastContext'
import {
  addEmbedOrigin,
  createEmbedConfig,
  listEmbedConfigs,
  setEmbedOriginActive,
  updateEmbedConfig,
} from '../../services/embedApi'

export default function EmbedManager() {
  const toast = useToast()
  const { applications, selectedAppId } = useOutletContext()
  const [configs, setConfigs] = useState([])
  const [loading, setLoading] = useState(true)
  const [createOpen, setCreateOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [form, setForm] = useState({
    name: 'Classroom Widget',
    title: 'Code Editor',
    theme: 'dark',
    origin: 'http://localhost:5173',
    enable_intellisense: true,
    enable_packages: false,
  })

  const clientId = selectedAppId || applications[0]?.id

  const load = async () => {
    if (!clientId) {
      setConfigs([])
      setLoading(false)
      return
    }
    setLoading(true)
    try {
      setConfigs(await listEmbedConfigs(clientId))
    } catch (err) {
      toast.error(err.message || 'Failed to load embed configs')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [clientId])

  const snippets = useMemo(() => {
    const first = configs[0]
    if (!first) return null
    const base = window.location.origin
    return {
      iframe: `<iframe\n  src="${base}/embed/${first.public_id}"\n  data-session="SESSION_TOKEN_FROM_YOUR_BACKEND"\n  width="100%" height="560"\n  sandbox="allow-scripts allow-same-origin allow-forms"\n  allow="clipboard-write"\n></iframe>`,
      backend: `# Customer backend (keep API key server-side)\nPOST /api/v1/embed/sessions\nX-API-Key: btc_live_...\n{"public_id":"${first.public_id}","origin":"https://your-app.example"}`,
    }
  }, [configs])

  const onCreate = async (e) => {
    e.preventDefault()
    if (!clientId) return
    setBusy(true)
    try {
      await createEmbedConfig(clientId, {
        name: form.name,
        title: form.title,
        theme: form.theme,
        enable_intellisense: form.enable_intellisense,
        enable_packages: form.enable_packages,
        origins: form.origin ? [{ origin: form.origin }] : [],
      })
      setCreateOpen(false)
      toast.success('Embed configuration created')
      await load()
    } catch (err) {
      toast.error(err.message || 'Create failed')
    } finally {
      setBusy(false)
    }
  }

  const copy = async (text) => {
    try {
      await navigator.clipboard.writeText(text)
      toast.success('Copied')
    } catch {
      toast.error('Copy failed')
    }
  }

  if (loading) return <LoadingSkeleton className="h-40 w-full" />

  return (
    <div className="mx-auto max-w-5xl space-y-6 p-6">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-xs uppercase tracking-[0.2em] text-[var(--accent)]">Integrations</p>
          <h1 className="text-2xl font-semibold text-[var(--ink)]">Embed Manager</h1>
          <p className="text-sm text-[var(--muted)]">
            Authorize domains, customize the widget, and mint short-lived sessions from your backend.
            Never put long-lived API keys in the browser.
          </p>
        </div>
        <Button type="button" onClick={() => setCreateOpen(true)} disabled={!clientId}>
          <Plus className="mr-1 h-4 w-4" />
          Create configuration
        </Button>
      </header>

      {!clientId ? (
        <EmptyState title="Select an application" description="Create or select a client application first." />
      ) : null}

      {configs.length === 0 && clientId ? (
        <EmptyState title="No embed configurations" description="Create one to generate iframe snippets." />
      ) : null}

      <div className="space-y-4">
        {configs.map((cfg) => (
          <div key={cfg.id} className="rounded-xl border border-[var(--border)] bg-[var(--panel-2)] p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="font-semibold text-[var(--ink)]">{cfg.name}</h2>
                <p className="font-mono text-xs text-[var(--muted)]">{cfg.public_id}</p>
              </div>
              <Button
                type="button"
                variant="ghost"
                onClick={async () => {
                  await updateEmbedConfig(cfg.id, { is_active: !cfg.is_active })
                  await load()
                }}
              >
                {cfg.is_active ? 'Disable' : 'Enable'}
              </Button>
            </div>
            <p className="mt-2 text-sm text-[var(--muted)]">
              Theme {cfg.theme} · Lang {cfg.default_language_id} · TTL {cfg.session_ttl_seconds}s
            </p>
            <ul className="mt-3 space-y-1 text-sm">
              {(cfg.origins || []).map((o) => (
                <li key={o.id} className="flex items-center justify-between gap-2">
                  <code className="text-xs">{o.origin}</code>
                  <Button
                    type="button"
                    variant="ghost"
                    onClick={async () => {
                      await setEmbedOriginActive(cfg.id, o.id, !o.is_active)
                      await load()
                    }}
                  >
                    {o.is_active ? 'Deactivate' : 'Activate'}
                  </Button>
                </li>
              ))}
            </ul>
            <form
              className="mt-3 flex flex-wrap gap-2"
              onSubmit={async (ev) => {
                ev.preventDefault()
                const fd = new FormData(ev.currentTarget)
                const origin = String(fd.get('origin') || '')
                if (!origin) return
                try {
                  await addEmbedOrigin(cfg.id, origin)
                  ev.currentTarget.reset()
                  await load()
                } catch (err) {
                  toast.error(err.message || 'Origin rejected')
                }
              }}
            >
              <input
                name="origin"
                placeholder="https://app.example.com"
                className="min-w-[240px] flex-1 rounded border border-[var(--border)] bg-transparent px-2 py-1 text-sm"
              />
              <Button type="submit" variant="ghost">
                Add domain
              </Button>
            </form>
          </div>
        ))}
      </div>

      {snippets ? (
        <div className="space-y-3">
          <div className="rounded-xl border border-[var(--border)] p-4">
            <div className="mb-2 flex items-center justify-between">
              <h3 className="text-sm font-semibold">iframe snippet</h3>
              <Button type="button" variant="ghost" onClick={() => copy(snippets.iframe)}>
                <Copy className="h-4 w-4" />
              </Button>
            </div>
            <pre className="overflow-x-auto whitespace-pre-wrap font-mono text-xs text-[var(--muted)]">
              {snippets.iframe}
            </pre>
          </div>
          <div className="rounded-xl border border-[var(--border)] p-4">
            <div className="mb-2 flex items-center justify-between">
              <h3 className="text-sm font-semibold">Session minting (backend)</h3>
              <Button type="button" variant="ghost" onClick={() => copy(snippets.backend)}>
                <Copy className="h-4 w-4" />
              </Button>
            </div>
            <pre className="overflow-x-auto whitespace-pre-wrap font-mono text-xs text-[var(--muted)]">
              {snippets.backend}
            </pre>
          </div>
        </div>
      ) : null}

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Create embed configuration">
        <form className="space-y-3" onSubmit={onCreate}>
          <label className="block text-sm">
            Name
            <input
              className="mt-1 w-full rounded border border-[var(--border)] bg-transparent px-2 py-1"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              required
            />
          </label>
          <label className="block text-sm">
            Title
            <input
              className="mt-1 w-full rounded border border-[var(--border)] bg-transparent px-2 py-1"
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
            />
          </label>
          <label className="block text-sm">
            First authorized origin
            <input
              className="mt-1 w-full rounded border border-[var(--border)] bg-transparent px-2 py-1"
              value={form.origin}
              onChange={(e) => setForm({ ...form, origin: e.target.value })}
              placeholder="http://localhost:5173"
            />
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={form.enable_intellisense}
              onChange={(e) => setForm({ ...form, enable_intellisense: e.target.checked })}
            />
            IntelliSense
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={form.enable_packages}
              onChange={(e) => setForm({ ...form, enable_packages: e.target.checked })}
            />
            Packages
          </label>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="ghost" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={busy}>
              Create
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
