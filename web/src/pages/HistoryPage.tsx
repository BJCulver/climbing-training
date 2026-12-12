import { useEffect, useMemo, useState } from 'react'
import { listSessions, type Session } from '../lib/api'
import {
  LEVEL_LABELS,
  TYPE_ABBR,
  buildCalendar,
  colorLevel,
  sessionAbbr,
  type ColorMetric,
} from '../lib/calendar'
import { SESSION_TYPES, formatDay, localDate, sessionTypeLabel } from '../lib/constants'
import './HistoryPage.css'

const WEEKDAYS = ['M', 'T', 'W', 'T', 'F', 'S', 'S']

function describe(s: Session): string {
  const types = [s.session_type, ...s.extra_types].map(sessionTypeLabel).join(' + ')
  const parts = [types]
  if (s.duration_min != null) parts.push(`${s.duration_min} min`)
  parts.push(`effort ${s.effort ?? '–'}`, `pain ${s.pain ?? '–'}`)
  return parts.join(', ')
}

export function HistoryPage() {
  const [sessions, setSessions] = useState<Session[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [metric, setMetric] = useState<ColorMetric>('pain')
  const [selected, setSelected] = useState<Session | null>(null)
  const today = localDate()

  useEffect(() => {
    listSessions()
      .then(setSessions)
      .catch((e: Error) => setError(e.message))
  }, [])

  const weeks = useMemo(() => buildCalendar(sessions ?? [], today), [sessions, today])

  if (error) return <main><p role="alert">Couldn't load sessions: {error}</p></main>
  if (!sessions) return <main><p>Loading…</p></main>

  return (
    <main>
      <h1>History</h1>
      <section>
        <div className="cal-toolbar">
          <fieldset className="segmented">
            <legend>Color by</legend>
            {(['pain', 'effort'] as const).map((m) => (
              <label key={m}>
                <input
                  type="radio"
                  name="color-metric"
                  value={m}
                  checked={metric === m}
                  onChange={() => setMetric(m)}
                />
                {m === 'pain' ? 'Pain' : 'Effort'}
              </label>
            ))}
          </fieldset>
        </div>

        {sessions.length === 0 && <p>No sessions logged yet. Log one and it shows up here.</p>}

        <div className="cal" data-metric={metric} role="grid" aria-label="Sessions by week">
          <div className="cal-row cal-head" role="row">
            <span role="columnheader" aria-label="Week of" />
            {WEEKDAYS.map((d, i) => (
              <span key={i} role="columnheader">
                {d}
              </span>
            ))}
          </div>
          {weeks.map((week) => (
            <div className="cal-row" role="row" key={week.start}>
              <span className="cal-week" role="rowheader">
                {formatDay(week.start)}
              </span>
              {week.days.map((day) => (
                <div
                  key={day.date}
                  role="gridcell"
                  aria-label={formatDay(day.date)}
                  className="cal-day"
                  data-today={day.date === today || undefined}
                  data-future={day.date > today || undefined}
                >
                  {day.sessions.map((s) => {
                    const level = colorLevel(s[metric], metric)
                    return (
                      <button
                        key={s.session_id}
                        type="button"
                        className="cal-seg"
                        data-level={level ?? 'none'}
                        aria-pressed={selected?.session_id === s.session_id}
                        aria-label={`${formatDay(s.date)}: ${describe(s)}`}
                        onClick={() =>
                          setSelected(selected?.session_id === s.session_id ? null : s)
                        }
                      >
                        {sessionAbbr(s)}
                      </button>
                    )
                  })}
                </div>
              ))}
            </div>
          ))}
        </div>

        {selected && (
          <p className="cal-detail" role="status">
            <strong>{formatDay(selected.date)}</strong> — {describe(selected)}
            {selected.notes && <span className="hint"> · {selected.notes}</span>}
          </p>
        )}
      </section>

      <section className="cal-legend" data-metric={metric}>
        <h2>{metric === 'pain' ? 'Pain' : 'Effort'}</h2>
        <ul className="cal-scale">
          {LEVEL_LABELS[metric].map((label, level) => (
            <li key={label}>
              <span className="cal-swatch" data-level={level} aria-hidden="true" />
              {label}
            </li>
          ))}
          <li>
            <span className="cal-swatch" data-level="none" aria-hidden="true" />
            not logged
          </li>
        </ul>
        <h2>Types</h2>
        <ul className="cal-types">
          {SESSION_TYPES.filter((t) => t.value !== 'rest').map((t) => (
            <li key={t.value}>
              <strong>{TYPE_ABBR[t.value]}</strong> {t.label}
            </li>
          ))}
        </ul>
      </section>
    </main>
  )
}
