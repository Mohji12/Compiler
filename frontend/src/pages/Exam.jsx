import Editor from '@monaco-editor/react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import { examFetch } from '../services/assessmentApi'
import '../monacoSetup'

function readSession(searchParams) {
  const hash = window.location.hash.replace(/^#/, '')
  const hp = new URLSearchParams(hash)
  const fromHash = hp.get('session')
  if (fromHash) {
    hp.delete('session')
    const next = hp.toString()
    window.history.replaceState(
      null,
      '',
      `${window.location.pathname}${window.location.search}${next ? `#${next}` : ''}`,
    )
    return fromHash
  }
  return searchParams.get('session') || ''
}

export default function Exam() {
  const { attemptPublicId } = useParams()
  const [searchParams, setSearchParams] = useSearchParams()
  const [session, setSession] = useState(() => readSession(searchParams))
  const [meta, setMeta] = useState(null)
  const [questionId, setQuestionId] = useState(null)
  const [question, setQuestion] = useState(null)
  const [languageId, setLanguageId] = useState(71)
  const [code, setCode] = useState('')
  const [stdin, setStdin] = useState('')
  const [output, setOutput] = useState('')
  const [status, setStatus] = useState('Connecting…')
  const [seconds, setSeconds] = useState(0)
  const [running, setRunning] = useState(false)
  const [draftStatus, setDraftStatus] = useState({})
  const autosaveRef = useRef(null)

  const loadQuestion = useCallback(
    async (qid) => {
      const q = await examFetch(`/questions/${qid}`, session)
      setQuestion(q)
      setQuestionId(qid)
      const starter = q.starter_code?.[String(languageId)] || q.starter_code?.[languageId] || ''
      setCode(starter || code || '')
      setStdin(q.samples?.[0]?.stdin || '')
      setDraftStatus((s) => ({ ...s, [qid]: s[qid] || 'unattempted' }))
    },
    [session, languageId],
  )

  useEffect(() => {
    if (searchParams.get('session')) {
      const next = new URLSearchParams(searchParams)
      next.delete('session')
      setSearchParams(next, { replace: true })
    }
  }, [])

  useEffect(() => {
    if (!session) {
      setStatus('Missing exam session token')
      return
    }
    let cancelled = false
    ;(async () => {
      try {
        let me = await examFetch('/me', session)
        if (me.status === 'not_started') {
          me = await examFetch('/start', session, { method: 'POST', body: '{}' })
        }
        if (cancelled) return
        setMeta(me)
        setSeconds(me.seconds_remaining)
        setStatus(me.status)
        const first = me.question_order?.[0]
        if (first) await loadQuestion(first)
      } catch (err) {
        setStatus(String(err.message || err))
      }
    })()
    return () => {
      cancelled = true
    }
  }, [session])

  useEffect(() => {
    if (!meta) return
    const t = setInterval(() => {
      setSeconds((s) => Math.max(0, s - 1))
    }, 1000)
    return () => clearInterval(t)
  }, [meta])

  useEffect(() => {
    if (!meta || !questionId || !session) return
    const interval = (meta.autosave_interval_seconds || 30) * 1000
    autosaveRef.current = setInterval(() => {
      examFetch('/draft', session, {
        method: 'POST',
        body: JSON.stringify({
          question_id: questionId,
          language_id: languageId,
          source_code: code,
        }),
      })
        .then(() => setDraftStatus((s) => ({ ...s, [questionId]: 'attempted' })))
        .catch(() => {})
    }, interval)
    return () => clearInterval(autosaveRef.current)
  }, [meta, questionId, languageId, code, session])

  useEffect(() => {
    const onVis = () => {
      if (document.hidden && session) {
        examFetch('/activity', session, {
          method: 'POST',
          body: JSON.stringify({ event_type: 'tab_switch' }),
        }).catch(() => {})
      }
    }
    document.addEventListener('visibilitychange', onVis)
    return () => document.removeEventListener('visibilitychange', onVis)
  }, [session])

  const clock = useMemo(() => {
    const m = Math.floor(seconds / 60)
    const s = seconds % 60
    return `${m}:${String(s).padStart(2, '0')}`
  }, [seconds])

  const run = async () => {
    setRunning(true)
    try {
      const res = await examFetch('/run', session, {
        method: 'POST',
        body: JSON.stringify({
          question_id: questionId,
          language_id: languageId,
          source_code: code,
          stdin,
        }),
      })
      setSeconds(res.seconds_remaining ?? seconds)
      setOutput(JSON.stringify(res.results, null, 2))
      setDraftStatus((s) => ({ ...s, [questionId]: 'attempted' }))
    } catch (err) {
      setOutput(String(err.message || err))
    } finally {
      setRunning(false)
    }
  }

  const submit = async () => {
    setRunning(true)
    try {
      const key = `sub-${questionId}-${Date.now()}`
      const res = await examFetch('/submit', session, {
        method: 'POST',
        body: JSON.stringify({
          question_id: questionId,
          language_id: languageId,
          source_code: code,
          idempotency_key: key,
        }),
      })
      setOutput(JSON.stringify(res, null, 2))
      setDraftStatus((s) => ({ ...s, [questionId]: 'submitted' }))
    } catch (err) {
      setOutput(String(err.message || err))
    } finally {
      setRunning(false)
    }
  }

  const finish = async () => {
    try {
      const res = await examFetch('/finalize', session, { method: 'POST', body: '{}' })
      setStatus(res.status)
      setOutput(JSON.stringify(res, null, 2))
    } catch (err) {
      setOutput(String(err.message || err))
    }
  }

  if (!session) {
    return (
      <p className="p-6 text-red-400">
        Exam requires a short-lived session from your LMS backend (X-API-Key → POST /assessments/sessions).
        attempt={attemptPublicId}
      </p>
    )
  }

  return (
    <div className="flex min-h-screen flex-col bg-slate-950 text-slate-100">
      <header className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 px-3 py-2">
        <div>
          <strong>{meta?.assessment_name || 'Assessment'}</strong>
          <span className="ml-2 text-xs opacity-60">{meta?.candidate_name}</span>
          <span className="ml-2 text-xs opacity-60">{status}</span>
        </div>
        <div className="font-mono text-lg text-amber-300" title="Server-authoritative remaining time (approx)">
          {clock}
        </div>
        <Buttonish onClick={finish}>Finish exam</Buttonish>
      </header>

      <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
        <aside className="w-full border-b border-slate-800 p-2 lg:w-56 lg:border-b-0 lg:border-r">
          <p className="mb-2 text-xs opacity-60">Questions</p>
          {(meta?.question_order || []).map((qid, idx) => (
            <button
              key={qid}
              type="button"
              className={`mb-1 block w-full rounded px-2 py-1 text-left text-sm ${
                qid === questionId ? 'bg-slate-800' : 'hover:bg-slate-900'
              }`}
              onClick={() => loadQuestion(qid)}
            >
              Q{idx + 1}{' '}
              <span className="text-xs opacity-50">{draftStatus[qid] || 'unattempted'}</span>
            </button>
          ))}
        </aside>

        <main className="min-w-0 flex-1 p-3">
          {question ? (
            <>
              <h2 className="text-lg font-medium">{question.title}</h2>
              <p className="mt-1 whitespace-pre-wrap text-sm opacity-80">{question.description}</p>
              <div className="mt-2 grid gap-2 text-xs md:grid-cols-2">
                <pre className="rounded bg-slate-900 p-2">Input: {question.input_format}</pre>
                <pre className="rounded bg-slate-900 p-2">Output: {question.output_format}</pre>
              </div>
              {question.samples?.length ? (
                <div className="mt-2 text-xs">
                  <p className="opacity-60">Sample cases</p>
                  {question.samples.map((s) => (
                    <pre key={s.public_id} className="mt-1 rounded bg-slate-900 p-2">
                      in: {s.stdin}
                      {'\n'}out: {s.expected_stdout}
                    </pre>
                  ))}
                </div>
              ) : null}
            </>
          ) : (
            <p className="opacity-60">Select a question</p>
          )}
        </main>

        <section className="flex w-full flex-col border-t border-slate-800 lg:w-[48%] lg:border-l lg:border-t-0">
          <div className="flex flex-wrap gap-2 border-b border-slate-800 p-2">
            <select
              className="rounded border border-slate-700 bg-transparent px-2 py-1 text-sm"
              value={languageId}
              onChange={(e) => setLanguageId(Number(e.target.value))}
            >
              {(meta?.allowed_language_ids || [71]).map((id) => (
                <option key={id} value={id}>
                  lang {id}
                </option>
              ))}
            </select>
            <Buttonish disabled={running || seconds <= 0} onClick={run}>
              Run Code
            </Buttonish>
            <Buttonish disabled={running || seconds <= 0} onClick={submit}>
              Submit Code
            </Buttonish>
          </div>
          <div className="h-72 min-h-0 flex-1">
            <Editor
              height="100%"
              theme="vs-dark"
              language="python"
              value={code}
              onChange={(v) => setCode(v ?? '')}
              options={{ fontSize: 14, minimap: { enabled: false }, automaticLayout: true }}
            />
          </div>
          <div className="border-t border-slate-800 p-2">
            <label className="text-xs opacity-60">stdin (run only)</label>
            <textarea
              className="mt-1 w-full rounded border border-slate-700 bg-transparent p-2 font-mono text-xs"
              rows={2}
              value={stdin}
              onChange={(e) => setStdin(e.target.value)}
            />
            <pre className="mt-2 max-h-40 overflow-auto rounded bg-slate-900 p-2 font-mono text-xs">{output}</pre>
          </div>
        </section>
      </div>
    </div>
  )
}

function Buttonish({ children, ...props }) {
  return (
    <button
      type="button"
      className="rounded bg-sky-600 px-3 py-1 text-sm font-medium text-white disabled:opacity-40"
      {...props}
    >
      {children}
    </button>
  )
}
