import { useCallback, useEffect, useMemo, useState } from 'react'
import { SessionEditor } from '../components/SessionEditor'
import { listSessions, type Session, type SessionTypeDef } from '../lib/api'
import {
  LEVELS,
  buildCalendar,
  colorLevel,
  type ColorMetric,
} from '../lib/calendar'
import { formatDay, localDate } from '../lib/constants'
import { failure } from '../lib/report'
import { pickableTypes, sessionAbbr, typeLabel, useSessionTypes } from '../lib/sessionTypes'
import './HistoryPage.css'

const WEEKDAYS = ['M', 'T', 'W', 'T', 'F', 'S', 'S']

function describe(types: SessionTypeDef[], s: Session): string {
  const parts = [[s.session_type, ...s.extra_types].map((k) => typeLabel(types, k)).join(' + ')]
  if (s.duration_min != null) parts.push(`${s.duration_min} min`)
  parts.push(`effort ${s.effort ?? '–'}`, `pain ${s.pain ?? '–'}`)
  return parts.join(', ')
}

export function HistoryPage() {
  const [sessions, setSessions] = useState<Session[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [metric, setMetric] = useState<ColorMetric>('pain')
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [editing, setEditing] = useState(false)
  const { types } = useSessionTypes()
  const today = localDate()

  const load = useCallback(() => {
    listSessions()
      .then(setSessions)
      .catch((e) => setError(failure('load history', e)))
  }, [])
  useEffect(load, [load])

  function select(id: string | null) {
    setSelectedId(id)
    setEditing(false)
  }

  const weeks = useMemo(() => buildCalendar(sessions ?? [], today), [sessions, today])

  if (error) return <main><p role="alert">Couldn't load sessions. {error}</p></main>
  if (!sessions) return <main><p>Loading…</p></main>

  const selected = sessions.find((s) => s.session_id === selectedId)

  // Hidden types stay in the legend while the calendar still shows them.
  const usedTypes = sessions.flatMap((s) => [s.session_type ?? null, ...s.extra_types])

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
                        aria-pressed={selectedId === s.session_id}
                        aria-label={`${formatDay(s.date)}: ${describe(types, s)}`}
                        onClick={() => select(selectedId === s.session_id ? null : s.session_id)}
                      >
                        {sessionAbbr(types, s)}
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
            <strong>{formatDay(selected.date)}</strong> — {describe(types, selected)}
            {selected.notes && <span className="hint"> · {selected.notes}</span>}
          </p>
        )}
        {selected && !editing && (
          <button type="button" onClick={() => setEditing(true)}>
            Edit session
          </button>
        )}
        {selected && editing && (
          <SessionEditor
            key={selected.session_id}
            session={selected}
            onChanged={() => {
              setEditing(false)
              load()
            }}
            onCancel={() => setEditing(false)}
          />
        )}
      </section>

      <section className="cal-legend" data-metric={metric}>
        <h2>{metric === 'pain' ? 'Pain' : 'Effort'}</h2>
        <ol className="cal-scale" aria-label={`${metric} 0 to 10`}>
          {LEVELS.map((value) => (
            <li key={value} className="cal-swatch" data-level={colorLevel(value, metric)}>
              {value}
            </li>
          ))}
        </ol>
        <p className="cal-none">
          <span className="cal-swatch" data-level="none" aria-hidden="true" /> not logged
        </p>
        <h2>Types</h2>
        <ul className="cal-types">
          {pickableTypes(types, usedTypes)
            .filter((t) => t.key !== 'rest')
            .map((t) => (
              <li key={t.key}>
                <strong>{t.abbr}</strong> {t.label}
              </li>
            ))}
        </ul>
      </section>
    </main>
  )
}
