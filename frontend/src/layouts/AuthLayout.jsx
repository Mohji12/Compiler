import { Code2 } from 'lucide-react'
import { Outlet } from 'react-router-dom'

export default function AuthLayout() {
  return (
    <div className="grid min-h-full lg:grid-cols-2">
      <div className="relative hidden overflow-hidden bg-[#0b1220] p-10 text-slate-100 lg:flex lg:flex-col lg:justify-between">
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_left,rgba(45,212,191,0.18),transparent_45%),radial-gradient(circle_at_bottom_right,rgba(59,130,246,0.12),transparent_40%)]" />
        <div className="relative">
          <div className="mb-8 flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-teal-400/15 text-teal-300">
              <Code2 className="h-6 w-6" />
            </div>
            <div>
              <div className="text-lg font-semibold">btcCode Studio</div>
              <div className="text-sm text-slate-400">Compiler-as-a-Service</div>
            </div>
          </div>
          <h1 className="max-w-md text-3xl font-semibold leading-tight">
            Ship multi-language code execution into your products.
          </h1>
          <p className="mt-4 max-w-md text-sm leading-relaxed text-slate-400">
            Authenticate once, create applications, issue API keys, and monitor
            real execution usage from a single developer platform.
          </p>
        </div>
        <pre className="relative overflow-hidden rounded-2xl border border-white/10 bg-black/30 p-5 font-mono text-xs leading-6 text-teal-100/90">
{`POST /api/v1/developer/execute
X-API-Key: btc_live_••••••••

{
  "language_id": 71,
  "source_code": "print(10 + 20)",
  "stdin": ""
}`}
        </pre>
      </div>
      <div className="flex items-center justify-center bg-[var(--bg)] px-6 py-10">
        <div className="w-full max-w-md page-enter">
          <Outlet />
        </div>
      </div>
    </div>
  )
}
