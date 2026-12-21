/**
 * Assessment helpers for server-side @btccode/sdk usage.
 * Do not call these from browsers with long-lived API keys.
 */

export interface AssessmentSessionCreate {
  assessment_public_id: string
  external_candidate_id: string
}

export interface AssessmentSessionResponse {
  session_token: string
  attempt_public_id: string
  assessment_public_id: string
  exam_url: string
  status: string
}

export async function createAssessmentSession(
  apiBase: string,
  apiKey: string,
  body: AssessmentSessionCreate,
): Promise<AssessmentSessionResponse> {
  if (!apiKey || apiKey.startsWith('embsess_') || apiKey.startsWith('asmt_')) {
    throw new Error('createAssessmentSession requires a developer API key on the server')
  }
  const res = await fetch(`${apiBase.replace(/\/$/, '')}/assessments/sessions`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
      'X-API-Key': apiKey,
    },
    body: JSON.stringify(body),
  })
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}

export async function getAttemptResult(
  apiBase: string,
  apiKey: string,
  attemptPublicId: string,
): Promise<Record<string, unknown>> {
  const res = await fetch(
    `${apiBase.replace(/\/$/, '')}/assessments/results/${encodeURIComponent(attemptPublicId)}`,
    { headers: { Accept: 'application/json', 'X-API-Key': apiKey } },
  )
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}
