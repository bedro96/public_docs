'use client'

import { useState } from 'react'

export function RatingHistogram({ ratings }: { ratings: number[] }) {
  const [buckets, setBuckets] = useState<Record<string, number> | null>(null)

  async function load() {
    // Dynamic import(): the histogram code is a separate client chunk,
    // fetched only when the button is clicked.
    const { buildHistogram } = await import('@/lib/histogram')
    setBuckets(buildHistogram(ratings))
  }

  return (
    <div>
      <button type="button" data-testid="histogram-button" onClick={load}>
        Show rating histogram
      </button>
      {buckets && (
        <pre data-testid="histogram">
          {Object.entries(buckets)
            .map(([range, n]) => `${range}: ${'#'.repeat(n)} ${n}`)
            .join('\n')}
        </pre>
      )}
    </div>
  )
}
