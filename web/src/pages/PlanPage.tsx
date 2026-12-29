import {
  CellStyleModule,
  ClientSideRowModelModule,
  ModuleRegistry,
  RowStyleModule,
  TextEditorModule,
  TooltipModule,
  themeQuartz,
  type CellClassParams,
  type CellEditRequestEvent,
  type ColDef,
  type RowClassParams,
} from 'ag-grid-community'
import { AgGridReact } from 'ag-grid-react'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { getAllWeeks, updateTarget, type WeekPlan } from '../lib/api'
import { localDate } from '../lib/constants'
import { failure } from '../lib/report'
import {
  buildRows,
  cellDisplay,
  parseTarget,
  planColumns,
  shortBlockName,
  type PlanRow,
} from '../lib/planGrid'
import { useSessionTypes } from '../lib/sessionTypes'
import './PlanPage.css'

// Only what this grid uses — AllCommunityModule roughly triples the bundle.
ModuleRegistry.registerModules([
  ClientSideRowModelModule,
  TextEditorModule,
  CellStyleModule,
  RowStyleModule,
  TooltipModule,
])

// The app's own colors, so the grid follows light and dark mode with everything else.
const gridTheme = themeQuartz.withParams({
  backgroundColor: 'var(--surface)',
  foregroundColor: 'var(--text)',
  headerBackgroundColor: 'var(--surface-2)',
  borderColor: 'var(--border)',
  accentColor: 'var(--accent)',
  browserColorScheme: 'inherit',
})

/**
 * The whole cycle as a grid: one row per calendar week, one column per
 * session type. Cells hold targets ("2", or "1–3" with a cap) and, once a
 * week has started, what you actually did, colored by status. Editing a
 * cell changes that template week's target.
 */
export function PlanPage() {
  const { types } = useSessionTypes()
  const [weeks, setWeeks] = useState<WeekPlan[] | null>(null)
  const [message, setMessage] = useState<string | null>(null)

  const load = useCallback(() => {
    getAllWeeks(localDate())
      .then(setWeeks)
      .catch((e) => setMessage(`Couldn't load the plan. ${failure('load plan', e)}`))
  }, [])

  useEffect(load, [load])

  const columns = useMemo(() => planColumns(types, weeks ?? []), [types, weeks])
  const rows = useMemo(() => weeks && buildRows(weeks, localDate(), columns), [weeks, columns])

  const columnDefs = useMemo<ColDef<PlanRow>[]>(
    () => [
      {
        // Compact so session-type columns fit on a phone; full label + dates in the tooltip.
        headerName: 'Week',
        pinned: 'left',
        width: 118,
        valueGetter: (p) =>
          p.data
            ? `${shortBlockName(p.data.block)} ${p.data.weekNumber}${p.data.sharedWith ? ' ↻' : ''}`
            : '',
        tooltipValueGetter: (p) =>
          p.data
            ? `${p.data.label}, ${p.data.dates}` +
              (p.data.sharedWith ? ` — shares targets with ${p.data.sharedWith} other week(s)` : '')
            : '',
      },
      ...columns.map<ColDef<PlanRow>>(({ key: value, label }) => ({
        headerName: label,
        colId: value,
        width: 92,
        editable: true,
        valueGetter: (p) => p.data?.cells[value]?.text ?? '',
        valueFormatter: (p) => cellDisplay(p.data?.cells[value]),
        cellClass: (p: CellClassParams<PlanRow>) => {
          const status = p.data?.cells[value]?.status
          return status ? `plan-cell-${status}` : ''
        },
      })),
    ],
    [columns],
  )

  // readOnlyEdit: the grid never mutates its own rows — it hands us the edit,
  // we save it, then reload from the server (the source of truth).
  async function onCellEditRequest(event: CellEditRequestEvent<PlanRow>) {
    const row = event.data
    const sessionType = event.colDef.colId!
    const parsed = parseTarget(String(event.newValue ?? ''))
    if (!parsed) {
      setMessage(`"${event.newValue}" isn't a target — use a number like 2, or a range like 1-3.`)
      return
    }
    try {
      await updateTarget(row.templateId, row.weekNumber, sessionType, parsed)
      setMessage(
        row.sharedWith
          ? `Saved — also applies to ${row.sharedWith} other ${row.block} week${row.sharedWith > 1 ? 's' : ''}.`
          : 'Saved.',
      )
      load()
    } catch (e) {
      setMessage(`Not saved. ${failure('save plan target', e)}`)
    }
  }

  if (rows === null) return message ? <p role="alert">{message}</p> : <p>Loading plan…</p>

  return (
    <main>
      <h1>Plan</h1>
      <p className="plan-legend">
        Tap a cell to edit (<code>2</code>, or <code>1-3</code> for a cap). ↻ = shares targets with
        another week.{' '}
        <span className="plan-cell-met">done</span>
        <span className="plan-cell-at_risk">behind</span>
        <span className="plan-cell-missed">missed</span>
        <span className="plan-cell-over">over cap</span>
      </p>
      {message && <p role="status">{message}</p>}
      <div className="plan-grid">
        <AgGridReact<PlanRow>
          theme={gridTheme}
          rowData={rows}
          columnDefs={columnDefs}
          // Rows are a calendar; sorting by a column would only scramble the weeks.
          defaultColDef={{ sortable: false }}
          getRowId={(p) => p.data.id}
          rowClassRules={{ 'plan-row-current': (p: RowClassParams<PlanRow>) => !!p.data?.current }}
          readOnlyEdit
          onCellEditRequest={onCellEditRequest}
          domLayout="autoHeight"
          suppressColumnVirtualisation
          singleClickEdit
          stopEditingWhenCellsLoseFocus
        />
      </div>
    </main>
  )
}
