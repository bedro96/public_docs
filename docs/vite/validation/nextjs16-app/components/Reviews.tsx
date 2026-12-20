import { cacheLife, cacheTag } from 'next/cache'
import { listReviews } from '@/lib/reviews'

// Cached component: its output is part of the static shell and is invalidated
// by updateTag(`reviews-${bookId}`) in the addReview Server Action.
export async function Reviews({ bookId }: { bookId: string }) {
  'use cache'
  cacheLife('minutes')
  cacheTag(`reviews-${bookId}`)

  const reviews = await listReviews(bookId)
  const avg = reviews.length ? reviews.reduce((s, r) => s + r.stars, 0) / reviews.length : 0

  return (
    <section data-testid="reviews">
      <h2>
        Reviews (<span data-testid="review-count">{reviews.length}</span>)
        {reviews.length > 0 && <span className="muted"> avg {avg.toFixed(1)}</span>}
      </h2>
      <p className="muted" data-testid="reviews-generated-at">cached render: {new Date().toISOString()}</p>
      {reviews.length === 0 ? (
        <p>No reviews yet.</p>
      ) : (
        <ul data-testid="review-list">
          {reviews.map((r) => (
            <li key={r.id}>
              <strong>{r.author}</strong> {'★'.repeat(r.stars)}
              {'☆'.repeat(5 - r.stars)}: {r.text}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
