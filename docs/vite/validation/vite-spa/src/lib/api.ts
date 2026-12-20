import type { Book, Review } from '../../server/books.ts'

export type { Book, Review }

async function json<T>(res: Response): Promise<T> {
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return res.json() as Promise<T>
}

export const fetchBooks = () => fetch('/api/books').then(json<Book[]>)

export const fetchBook = (id: string) =>
  fetch(`/api/books/${id}`).then(json<{ book: Book; reviews: Review[] }>)

export const addReview = (id: string, review: Omit<Review, 'id'>) =>
  fetch(`/api/books/${id}/reviews`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(review),
  }).then(json<Review>)
