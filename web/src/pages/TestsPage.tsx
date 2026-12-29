import { useEffect, useState } from 'react'
import { DateInput } from '../components/DateInput'
import {
  listCheckpoints,
  listResults,
  recordResult,
  type TestCheckpoint,
  type TestResult,
} from '../lib/api'
import { BENCHMARK_TESTS, localDate } from '../lib/constants'
import { failure } from '../lib/report'
import { useLogDate } from '../lib/today'

export function TestsPage() {
  const [checkpoints, setCheckpoints] = useState<TestCheckpoint[]>([])
  const [results, setResults] = useState<TestResult[]>([])
  const [checkpointId, setCheckpointId] = useState('')
  const [testName, setTestName] = useState(BENCHMARK_TESTS[0].name)
  const [value, setValue] = useState('')
  const { date, setDate } = useLogDate()
  const [saving, setSaving] = useState(false)
  const [loaded, setLoaded] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    Promise.all([listCheckpoints(), listResults()])
      .then(([cps, res]) => {
        setCheckpoints(cps)
        setResults(res)
        setLoaded(true)
        // Default to the next checkpoint that hasn't happened yet, else the last one.
        const today = localDate()
        const next = cps.find((c) => c.planned_date >= today) ?? cps[cps.length - 1]
        if (next) setCheckpointId(next.checkpoint_id)
      })
      .catch((e) => setError(`Couldn't load your tests. ${failure('load tests', e)}`))
  }, [])

  const unit = BENCHMARK_TESTS.find((t) => t.name === testName)!.unit

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault()
    setSaving(true)
    try {
      const saved = await recordResult({
        checkpoint_id: checkpointId,
        test_name: testName,
        result: value,
        unit,
        recorded_date: date,
      })
      setResults([...results, saved])
      setValue('')
      setError(null)
    } catch (e) {
      setError(`Not saved. ${failure('save test result', e)}`)
    } finally {
      setSaving(false)
    }
  }

  const byTest = new Map<string, TestResult[]>()
  for (const r of results) byTest.set(r.test_name, [...(byTest.get(r.test_name) ?? []), r])

  return (
    <main>
      <h1>Benchmark tests</h1>
      <form onSubmit={handleSubmit} aria-label="Record a test result">
        <label>
          Checkpoint
          <select value={checkpointId} onChange={(e) => setCheckpointId(e.target.value)} required>
            {checkpoints.map((c) => (
              <option key={c.checkpoint_id} value={c.checkpoint_id}>
                {c.checkpoint_label} ({c.planned_date})
              </option>
            ))}
          </select>
        </label>
        <label>
          Test
          <select value={testName} onChange={(e) => setTestName(e.target.value)}>
            {BENCHMARK_TESTS.map((t) => (
              <option key={t.name}>{t.name}</option>
            ))}
          </select>
        </label>
        <label>
          Result ({unit})
          <input value={value} onChange={(e) => setValue(e.target.value)} required />
        </label>
        <label>
          Test date
          <DateInput value={date} onChange={setDate} />
        </label>
        <button type="submit" disabled={!checkpointId || saving}>
          Save result
        </button>
      </form>
      {error && <p role="alert">{error}</p>}

      <section aria-label="Results so far">
        <h2>Results so far</h2>
        {loaded && byTest.size === 0 && <p>No results yet.</p>}
        <ul>
          {[...byTest.entries()].map(([name, rs]) => (
            <li key={name}>
              <strong>{name}</strong>:{' '}
              {rs.map((r) => `${r.result} ${r.unit ?? ''} (${r.recorded_date ?? '?'})`).join(' → ')}
            </li>
          ))}
        </ul>
      </section>
    </main>
  )
}
