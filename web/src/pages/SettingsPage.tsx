import { useState } from 'react'
import {
  ApiError,
  createSessionType,
  deleteSessionType,
  updateSessionType,
  type SessionTypeDef,
} from '../lib/api'
import { MAX_ABBR, suggestAbbr, useSessionTypes } from '../lib/sessionTypes'
import './SettingsPage.css'

interface TypeFields {
  label: string
  abbr: string
  tracked: boolean
}

/** Name, short code and plan setting — shared by "Add" and "Edit". */
function TypeFieldsInputs({
  value,
  onChange,
}: {
  value: TypeFields
  onChange: (next: TypeFields) => void
}) {
  return (
    <>
      <label>
        Name
        <input
          value={value.label}
          maxLength={40}
          required
          onChange={(e) => onChange({ ...value, label: e.target.value })}
        />
      </label>
      <label>
        Short code
        <input
          value={value.abbr}
          maxLength={MAX_ABBR}
          placeholder={suggestAbbr(value.label)}
          onChange={(e) => onChange({ ...value, abbr: e.target.value })}
        />
      </label>
      <fieldset>
        <label>
          <input
            type="checkbox"
            checked={value.tracked}
            onChange={(e) => onChange({ ...value, tracked: e.target.checked })}
          />
          Counts toward the plan
        </label>
      </fieldset>
    </>
  )
}

/** Trimmed fields, with the suggested code if none was typed. */
const cleaned = (f: TypeFields): TypeFields => ({
  label: f.label.trim(),
  abbr: f.abbr.trim() || suggestAbbr(f.label),
  tracked: f.tracked,
})

const isValid = (f: TypeFields) => {
  const { label, abbr } = cleaned(f)
  return !!label && !!abbr
}

const EMPTY: TypeFields = { label: '', abbr: '', tracked: true }

export function SettingsPage() {
  const { types, error: loadError, reload } = useSessionTypes()
  const [editing, setEditing] = useState<string | null>(null)
  const [edit, setEdit] = useState<TypeFields>(EMPTY)
  const [added, setAdded] = useState<TypeFields>(EMPTY)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<{ role: 'status' | 'alert'; text: string } | null>(null)

  /** Runs one change, then reloads so every page sees the new list. */
  async function save(change: () => Promise<unknown>, done: string): Promise<boolean> {
    setBusy(true)
    setMessage(null)
    try {
      await change()
      await reload()
      setMessage({ role: 'status', text: done })
      return true
    } catch (e) {
      const detail = e instanceof ApiError ? e.detail : null
      setMessage({ role: 'alert', text: detail ?? `Couldn't save: ${(e as Error).message}` })
      return false
    } finally {
      setBusy(false)
    }
  }

  async function handleAdd(event: React.FormEvent) {
    event.preventDefault()
    const fields = cleaned(added)
    if (await save(() => createSessionType(fields), `Added ${fields.label}.`)) setAdded(EMPTY)
  }

  async function handleEdit(event: React.FormEvent, key: string) {
    event.preventDefault()
    const fields = cleaned(edit)
    if (await save(() => updateSessionType(key, fields), `Saved ${fields.label}.`)) setEditing(null)
  }

  async function setHidden(t: SessionTypeDef, archived: boolean) {
    const done = archived ? `${t.label} is hidden.` : `${t.label} is back in your lists.`
    if (await save(() => updateSessionType(t.key, { archived }), done)) setEditing(null)
  }

  async function handleDelete(t: SessionTypeDef) {
    if (await save(() => deleteSessionType(t.key), `Deleted ${t.label}.`)) setEditing(null)
  }

  const visible = types.filter((t) => !t.archived)
  const hidden = types.filter((t) => t.archived)

  return (
    <main>
      <h1>Settings</h1>
      {loadError && <p role="alert">Couldn't load your session types: {loadError}</p>}
      {message && (
        <p className="settings-message" role={message.role}>
          {message.text}
        </p>
      )}

      <section aria-label="Session types">
        <h2>Session types</h2>
        <ul className="types">
          {visible.map((t) => (
            <li key={t.key}>
              {editing === t.key ? (
                <form aria-label={`Edit ${t.label}`} onSubmit={(e) => handleEdit(e, t.key)}>
                  <TypeFieldsInputs value={edit} onChange={setEdit} />
                  <button type="submit" disabled={busy || !isValid(edit)}>
                    Save
                  </button>
                  <div className="type-actions">
                    <button
                      type="button"
                      onClick={() => {
                        setEditing(null)
                        setMessage(null)
                      }}
                    >
                      Cancel
                    </button>
                    <button type="button" disabled={busy} onClick={() => setHidden(t, true)}>
                      Hide
                    </button>
                    <button
                      type="button"
                      className="danger"
                      disabled={busy}
                      onClick={() => handleDelete(t)}
                    >
                      Delete
                    </button>
                  </div>
                  <p className="type-hint">
                    Hiding keeps past sessions as they are. Only a type you've never used can be
                    deleted.
                  </p>
                </form>
              ) : (
                <div className="type-row">
                  <strong className="type-abbr">{t.abbr}</strong>
                  <span className="type-name">
                    {t.label}
                    {!t.tracked && <small>Not in the plan</small>}
                  </span>
                  <button
                    type="button"
                    aria-label={`Edit ${t.label}`}
                    onClick={() => {
                      setEdit({ label: t.label, abbr: t.abbr, tracked: t.tracked })
                      setEditing(t.key)
                      setMessage(null)
                    }}
                  >
                    Edit
                  </button>
                </div>
              )}
            </li>
          ))}
        </ul>
      </section>

      {hidden.length > 0 && (
        <section aria-label="Hidden types">
          <h2>Hidden</h2>
          <ul className="types">
            {hidden.map((t) => (
              <li key={t.key} className="type-row">
                <strong className="type-abbr">{t.abbr}</strong>
                <span className="type-name">{t.label}</span>
                <button
                  type="button"
                  aria-label={`Show ${t.label}`}
                  disabled={busy}
                  onClick={() => setHidden(t, false)}
                >
                  Show
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      <form aria-label="Add a type" onSubmit={handleAdd}>
        <h2>Add a type</h2>
        <TypeFieldsInputs value={added} onChange={setAdded} />
        <button type="submit" disabled={busy || !isValid(added)}>
          Add type
        </button>
      </form>
    </main>
  )
}
