/** Metrics as editable "key=value" lines — generic, since AI drafts can produce any keys. */
export function metricsToText(metrics: Record<string, number | string>): string {
  return Object.entries(metrics)
    .map(([k, v]) => `${k}=${v}`)
    .join('\n')
}

function parseLine(line: string): [string, number | string] | null {
  const [key, ...rest] = line.split('=')
  const value = rest.join('=').trim()
  if (!key.trim() || !value) return null
  return [key.trim(), Number.isNaN(Number(value)) ? value : Number(value)]
}

export function textToMetrics(text: string): Record<string, number | string> {
  return Object.fromEntries(text.split('\n').flatMap((line) => [parseLine(line)].filter((m) => m !== null)))
}

/** Lines textToMetrics leaves out, so they can be pointed out instead of lost. */
export function unreadableLines(text: string): string[] {
  return text.split('\n').filter((line) => line.trim() && !parseLine(line))
}
