import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { listSessionTypes } from '../lib/api'
import { failure } from '../lib/report'
import { DEFAULT_SESSION_TYPES, SessionTypesContext } from '../lib/sessionTypes'

export function SessionTypesProvider({ children }: { children: ReactNode }) {
  const [types, setTypes] = useState(DEFAULT_SESSION_TYPES)
  const [error, setError] = useState<string | null>(null)

  const reload = useCallback(
    () =>
      listSessionTypes()
        .then((loaded) => {
          setTypes(loaded)
          setError(null)
        })
        .catch((e) => setError(failure('load session types', e))),
    [],
  )
  useEffect(() => {
    void reload()
  }, [reload])

  const value = useMemo(() => ({ types, error, reload }), [types, error, reload])
  return <SessionTypesContext value={value}>{children}</SessionTypesContext>
}
