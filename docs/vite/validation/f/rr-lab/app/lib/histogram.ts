export function buildHistogram(ratings: number[]): Record<string, number> {
  const buckets: Record<string, number> = { '3.5-3.9': 0, '4.0-4.4': 0, '4.5-4.9': 0 }
  for (const r of ratings) {
    const key = r < 4 ? '3.5-3.9' : r < 4.5 ? '4.0-4.4' : '4.5-4.9'
    buckets[key]++
  }
  return buckets
}
