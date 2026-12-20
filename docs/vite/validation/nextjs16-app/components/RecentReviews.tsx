import { cacheLife, cacheTag } from 'next/cache'
import { listRecentReviews } from '@/lib/reviews'

// Invalidated with revalidateTag('recent-reviews', 'max') (stale-while-revalidate),
// unlike <Reviews>, which is invalidated with updateTag (read-your-own-writes).
export async function RecentReviews() {
  'use cache'
  cacheLife('minutes')
  cacheTag('recent-reviews')

  const recent = await listRecentReviews(3)

  return (
    <section data-testid="recent-reviews">
      <p className="muted" data-testid="recent-generated-at">cached render: {new Date().toISOString()}</p>
      <ul data-testid="recent-list">
        {recent.map((r) => (
          <li key={r.id}>
            book #{r.bookId}: {r.text}
          </li>
        ))}
      </ul>
    </section>
  )
}
