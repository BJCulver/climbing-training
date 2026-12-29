import { useEffect, useRef, useState } from 'react'
import { localDate } from './constants'

/** Runs when the app comes back into view: phones resume an installed app days later. */
export function useOnReturn(callback: () => void): void {
  const latest = useRef(callback)
  useEffect(() => {
    latest.current = callback
  })
  useEffect(() => {
    const onChange = () => {
      if (document.visibilityState === 'visible') latest.current()
    }
    document.addEventListener('visibilitychange', onChange)
    return () => document.removeEventListener('visibilitychange', onChange)
  }, [])
}

/** Today, checked again whenever the app comes back into view. */
export function useToday(): string {
  const [today, setToday] = useState(localDate)
  useOnReturn(() => setToday(localDate()))
  return today
}

/** The date in a logging form: today, or one picked today. Yesterday's pick doesn't linger. */
export function useLogDate(): { date: string; setDate: (date: string) => void; today: string } {
  const today = useToday()
  const [picked, setPicked] = useState<{ date: string; on: string } | null>(null)
  return {
    date: picked?.on === today ? picked.date : today,
    setDate: (date) => setPicked({ date, on: today }),
    today,
  }
}
