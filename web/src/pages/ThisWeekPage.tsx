import { useEffect, useState } from 'react'
import {
  getPlanHistory,
  getUpcomingWeek,
  getWeekPlan,
  type TargetStatus,
  type WeekPlan,
  type WeekStatus,
} from '../lib/api'
import { formatDay, formatRange, localDate } from '../lib/constants'
import { failure } from '../lib/report'
import { typeLabel, useSessionTypes } from '../lib/sessionTypes'

const TARGET_STATUS_TEXT: Record<TargetStatus, string> = {
  met: 'done',
  on_track: 'to do',
  at_risk: 'behind',
  missed: 'missed',
  over: 'over cap',
}

const WEEK_STATUS_TEXT: Record<WeekStatus, string> = {
  met: 'All targets met',
  on_track: 'On track',
  behind: 'Behind',
  missed: 'Missed targets',
  over: 'Over a cap',
}

function TargetRow({ t }: { t: WeekPlan['adherence']['targets'][number] }) {
  const { types } = useSessionTypes()
  const goal = t.max_count != null && t.max_count !== t.target ? `${t.target}–${t.max_count}` : `${t.target}`
  return (
    <li data-status={t.status}>
      <strong>{typeLabel(types, t.session_type)}</strong> {t.done} / {goal} <em>({TARGET_STATUS_TEXT[t.status]})</em>
      {t.description && <div>{t.description}</div>}
    </li>
  )
}

export function ThisWeekPage() {
  const { types } = useSessionTypes()
  const [week, setWeek] = useState<WeekPlan | null | undefined>(undefined)
  const [history, setHistory] = useState<WeekPlan[]>([])
  const [upcoming, setUpcoming] = useState<WeekPlan | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const today = localDate()
    Promise.all([getWeekPlan(today), getPlanHistory(today)])
      .then(async ([current, past]) => {
        setWeek(current)
        setHistory(past.filter((w) => w.week.week_start_date !== current?.week.week_start_date))
        if (current === null) setUpcoming(await getUpcomingWeek(today))
      })
      .catch((e) => setError(failure('load this week', e)))
  }, [])

  if (error) return <p role="alert">Couldn't load your plan. {error}</p>
  if (week === undefined) return <p>Loading plan…</p>

  return (
    <main>
      {week === null ? (
        upcoming ? (
          <section aria-label="Upcoming">
            <h1>
              Your plan starts {formatDay(upcoming.week.week_start_date)}: {upcoming.block_name} · week{' '}
              {upcoming.week.week_number}
            </h1>
            <h2>That week's targets</h2>
            <ul aria-label="Upcoming targets">
              {upcoming.prescription.targets.map((t) => (
                <li key={t.session_type}>
                  <strong>{typeLabel(types, t.session_type)}</strong> ×{t.count}
                  {t.max_count != null && t.max_count !== t.count && ` (max ${t.max_count})`}
                  {t.description && <div>{t.description}</div>}
                </li>
              ))}
            </ul>
            {upcoming.prescription.notes && <p>{upcoming.prescription.notes}</p>}
          </section>
        ) : (
          <p>No plan scheduled for this week.</p>
        )
      ) : (
        <section aria-label="This week">
          <h1>{week.block_name} · week {week.week.week_number}</h1>
          <p>
            {formatRange(week.week.week_start_date, week.week.week_end_date)} ·{' '}
            {week.adherence.days_left} day{week.adherence.days_left === 1 ? '' : 's'} left ·{' '}
            <strong>{WEEK_STATUS_TEXT[week.adherence.status]}</strong>
          </p>

          {week.adherence.callouts.length > 0 && (
            <ul aria-label="Deviations">
              {week.adherence.callouts.map((c) => (
                <li key={c}>{c}</li>
              ))}
            </ul>
          )}

          <h2>Targets</h2>
          <ul aria-label="Targets">
            {week.adherence.targets.map((t) => (
              <TargetRow key={t.session_type} t={t} />
            ))}
          </ul>

          {week.prescription.progression_rule && (
            <p>
              <strong>Progression:</strong> {week.prescription.progression_rule}
            </p>
          )}
          {week.prescription.notes && <p>{week.prescription.notes}</p>}
        </section>
      )}

      {history.length > 0 && (
        <section aria-label="Past weeks">
          <h2>Past weeks</h2>
          <ul>
            {history.map((w) => (
              <li key={w.week.week_start_date}>
                <strong>{w.week.label}</strong> — {WEEK_STATUS_TEXT[w.adherence.status]}
                {w.adherence.callouts.length > 0 && <div>{w.adherence.callouts.join(' · ')}</div>}
              </li>
            ))}
          </ul>
        </section>
      )}
    </main>
  )
}
