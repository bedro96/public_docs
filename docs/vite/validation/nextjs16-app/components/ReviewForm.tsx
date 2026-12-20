'use client'

import { useActionState } from 'react'
import { addReview, type ReviewState } from '@/app/actions'

const initial: ReviewState = { ok: false, message: '' }

export function ReviewForm({ bookId }: { bookId: string }) {
  const [state, formAction, pending] = useActionState(addReview, initial)

  return (
    <form action={formAction} data-testid="review-form">
      <h3>Add a review</h3>
      <input type="hidden" name="bookId" value={bookId} />
      <p>
        <input name="author" placeholder="Your name" required />{' '}
        <select name="stars" defaultValue="5" aria-label="Stars">
          {[5, 4, 3, 2, 1].map((n) => (
            <option key={n} value={n}>
              {n} ★
            </option>
          ))}
        </select>
      </p>
      <p>
        <textarea name="text" placeholder="What did you think?" rows={3} cols={50} required />
      </p>
      <button type="submit" disabled={pending} data-testid="review-submit">
        {pending ? 'Saving...' : 'Submit review'}
      </button>
      {state.message && (
        <p role="status" data-testid="review-status">
          {state.message}
        </p>
      )}
    </form>
  )
}
