import { pickPythonRuntimeId } from './runtimeSelection.js'

function assert(cond, msg) {
  if (!cond) throw new Error(msg || 'assertion failed')
}

const offlineJudge0 = [
  { id: 'python-standard', name: 'Python Standard', available: false },
  { id: 'python-enhanced', name: 'Python Enhanced', available: true },
]

assert(
  pickPythonRuntimeId(offlineJudge0, 'python-standard', {
    defaultRuntimeId: 'python-enhanced',
  }) === 'python-enhanced',
  'must override stale python-standard when Judge0 is down',
)

assert(
  pickPythonRuntimeId(offlineJudge0, null, {
    defaultRuntimeId: 'python-enhanced',
  }) === 'python-enhanced',
  'must pick enhanced from API default',
)

const bothUp = [
  { id: 'python-standard', name: 'Python Standard', available: true },
  { id: 'python-enhanced', name: 'Python Enhanced', available: true },
]

assert(
  pickPythonRuntimeId(bothUp, 'python-standard') === 'python-standard',
  'must keep standard when Judge0 is healthy',
)

assert(pickPythonRuntimeId([], 'python-standard') === null, 'empty catalogue → null')

console.log('runtimeSelection.test.js OK')
