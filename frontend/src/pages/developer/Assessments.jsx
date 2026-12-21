import { ClipboardList, Plus, Send } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import Button from '../../components/common/Button'
import EmptyState from '../../components/common/EmptyState'
import LoadingSkeleton from '../../components/common/LoadingSkeleton'
import Modal from '../../components/common/Modal'
import { useToast } from '../../context/ToastContext'
import {
  assignCandidates,
  createAssessment,
  createQuestion,
  getAssessmentStats,
  listAssessments,
  listQuestions,
  publishAssessment,
} from '../../services/assessmentApi'

export default function Assessments() {
  const toast = useToast()
  const { applications, selectedAppId } = useOutletContext()
  const clientId = selectedAppId || applications[0]?.id
  const [stats, setStats] = useState(null)
  const [questions, setQuestions] = useState([])
  const [assessments, setAssessments] = useState([])
  const [loading, setLoading] = useState(true)
  const [qOpen, setQOpen] = useState(false)
  const [aOpen, setAOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [qForm, setQForm] = useState({
    title: 'Sum of Two Numbers',
    description: 'Read two integers and print their sum.',
    difficulty: 'easy',
    topic: 'Basics',
    sample_input: '1 2',
    sample_output: '3',
    hidden_input: '10 20',
    hidden_output: '30',
  })
  const [aForm, setAForm] = useState({
    name: 'Programming Lab 1',
    duration_minutes: 60,
    passing_percentage: 40,
    candidate_id: 'student-001',
    question_id: '',
  })

  const load = async () => {
    if (!clientId) {
      setLoading(false)
      return
    }
    setLoading(true)
    try {
      const [s, q, a] = await Promise.all([
        getAssessmentStats(clientId),
        listQuestions(clientId),
        listAssessments(clientId),
      ])
      setStats(s)
      setQuestions(q)
      setAssessments(a)
      if (q[0] && !aForm.question_id) setAForm((f) => ({ ...f, question_id: String(q[0].id) }))
    } catch (err) {
      toast.error(err.message || 'Failed to load assessments')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [clientId])

  const onCreateQuestion = async () => {
    setBusy(true)
    try {
      await createQuestion(clientId, {
        title: qForm.title,
        description: qForm.description,
        difficulty: qForm.difficulty,
        topic: qForm.topic,
        max_marks: 100,
        supported_language_ids: [71],
        starter_code: { 71: 'a, b = map(int, input().split())\nprint(a + b)\n' },
        test_cases: [
          {
            name: 'Sample',
            case_type: 'sample',
            stdin: qForm.sample_input,
            expected_stdout: qForm.sample_output,
            is_visible: true,
            weight: 1,
          },
          {
            name: 'Hidden',
            case_type: 'hidden',
            stdin: qForm.hidden_input,
            expected_stdout: qForm.hidden_output,
            is_visible: false,
            weight: 2,
          },
        ],
      })
      setQOpen(false)
      toast.success('Question created')
      await load()
    } catch (err) {
      toast.error(err.message || 'Create failed')
    } finally {
      setBusy(false)
    }
  }

  const onCreateAssessment = async () => {
    if (!aForm.question_id) {
      toast.error('Create a question first')
      return
    }
    setBusy(true)
    try {
      const created = await createAssessment(clientId, {
        name: aForm.name,
        instructions: 'Read each problem carefully. Server timer is authoritative.',
        duration_minutes: Number(aForm.duration_minutes),
        passing_percentage: Number(aForm.passing_percentage),
        allowed_language_ids: [71],
        scoring_policy: 'weighted',
        questions: [{ question_id: Number(aForm.question_id), marks: 100 }],
      })
      await publishAssessment(created.id)
      await assignCandidates(created.id, [
        { external_candidate_id: aForm.candidate_id, display_name: aForm.candidate_id },
      ])
      setAOpen(false)
      toast.success('Assessment published and candidate assigned')
      await load()
    } catch (err) {
      toast.error(err.message || 'Assessment create failed')
    } finally {
      setBusy(false)
    }
  }

  if (loading) return <LoadingSkeleton className="h-48 w-full" />

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">Assessments</h1>
          <p className="text-sm opacity-70">Question bank, exam builder, and candidate results</p>
        </div>
        <div className="flex gap-2">
          <Button type="button" variant="secondary" onClick={() => setQOpen(true)}>
            <Plus className="mr-1 h-4 w-4" /> Question
          </Button>
          <Button type="button" onClick={() => setAOpen(true)}>
            <ClipboardList className="mr-1 h-4 w-4" /> Assessment
          </Button>
        </div>
      </div>

      {stats ? (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[
            ['Total', stats.total_assessments],
            ['Active', stats.active_assessments],
            ['Candidates', stats.assigned_candidates],
            ['Avg %', stats.average_marks_pct],
          ].map(([label, value]) => (
            <div key={label} className="rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-700 dark:bg-slate-900">
              <p className="text-xs uppercase opacity-60">{label}</p>
              <p className="text-2xl font-semibold">{value}</p>
            </div>
          ))}
        </div>
      ) : null}

      <section className="space-y-2">
        <h2 className="font-medium">Questions</h2>
        {!questions.length ? (
          <EmptyState title="No questions" description="Create a question with sample and hidden cases." />
        ) : (
          <ul className="divide-y rounded-lg border border-slate-200 dark:border-slate-700">
            {questions.map((q) => (
              <li key={q.id} className="flex items-center justify-between px-3 py-2 text-sm">
                <span>
                  {q.title} · {q.difficulty} · v{q.current_version}
                </span>
                <code className="text-xs opacity-60">{q.public_id}</code>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="space-y-2">
        <h2 className="font-medium">Assessments</h2>
        {!assessments.length ? (
          <EmptyState title="No assessments" description="Publish an assessment and assign candidates." />
        ) : (
          <ul className="divide-y rounded-lg border border-slate-200 dark:border-slate-700">
            {assessments.map((a) => (
              <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-sm">
                <span>
                  {a.name} · {a.status} · {a.duration_minutes}m · {a.total_marks} marks
                </span>
                <code className="text-xs opacity-60">{a.public_id}</code>
              </li>
            ))}
          </ul>
        )}
      </section>

      <p className="text-xs opacity-60">
        LMS flow: backend <code>POST /api/v1/assessments/sessions</code> with API key → open{' '}
        <code>/exam/:attemptPublicId#session=…</code>. See <code>docs/ASSESSMENTS.md</code>.
      </p>

      <Modal open={qOpen} onClose={() => setQOpen(false)} title="New question">
        <div className="space-y-2 text-sm">
          {['title', 'description', 'topic', 'sample_input', 'sample_output', 'hidden_input', 'hidden_output'].map(
            (key) => (
              <label key={key} className="block">
                <span className="text-xs opacity-70">{key}</span>
                <input
                  className="mt-1 w-full rounded border px-2 py-1 dark:bg-slate-900"
                  value={qForm[key]}
                  onChange={(e) => setQForm({ ...qForm, [key]: e.target.value })}
                />
              </label>
            ),
          )}
          <Button type="button" disabled={busy} onClick={onCreateQuestion}>
            Create
          </Button>
        </div>
      </Modal>

      <Modal open={aOpen} onClose={() => setAOpen(false)} title="New assessment">
        <div className="space-y-2 text-sm">
          <label className="block">
            Name
            <input
              className="mt-1 w-full rounded border px-2 py-1 dark:bg-slate-900"
              value={aForm.name}
              onChange={(e) => setAForm({ ...aForm, name: e.target.value })}
            />
          </label>
          <label className="block">
            Question
            <select
              className="mt-1 w-full rounded border px-2 py-1 dark:bg-slate-900"
              value={aForm.question_id}
              onChange={(e) => setAForm({ ...aForm, question_id: e.target.value })}
            >
              {questions.map((q) => (
                <option key={q.id} value={q.id}>
                  {q.title}
                </option>
              ))}
            </select>
          </label>
          <label className="block">
            Candidate external id
            <input
              className="mt-1 w-full rounded border px-2 py-1 dark:bg-slate-900"
              value={aForm.candidate_id}
              onChange={(e) => setAForm({ ...aForm, candidate_id: e.target.value })}
            />
          </label>
          <Button type="button" disabled={busy} onClick={onCreateAssessment}>
            <Send className="mr-1 h-4 w-4" /> Publish & assign
          </Button>
        </div>
      </Modal>
    </div>
  )
}
