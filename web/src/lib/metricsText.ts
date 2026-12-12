/** Metrics as editable "key=value" lines — generic, since AI drafts can produce any keys. */
export function metricsToText(metrics: Record<string, number | string>): string {
  return Object.entries(metrics)
    .map(([k, v]) => `${k}=${v}`)
    .join('\n')
}

export function textToMetrics(text: string): Record<string, number | string> {
  const metrics: Record<string, number | string> = {}
  for (const line of text.split('\n')) {
    const [key, ...rest] = line.split('=')
    const value = rest.join('=').trim()
    if (!key.trim() || !value) continue
    metrics[key.trim()] = value !== '' && !Number.isNaN(Number(value)) ? Number(value) : value
  }
  return metrics
}
