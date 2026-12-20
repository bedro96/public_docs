export type Review = {
  id: number
  bookId: string
  author: string
  stars: number
  text: string
}

type Store = { nextId: number; reviews: Review[] }

// globalThis keeps one store per server process even if the module is evaluated
// more than once (dev server, separate server layers).
const g = globalThis as typeof globalThis & { __bookshelfReviews?: Store }

const store: Store = (g.__bookshelfReviews ??= {
  nextId: 4,
  reviews: [
    { id: 1, bookId: '1', author: 'dana', stars: 5, text: 'Beautiful prose, the tide metaphor stays with you.' },
    { id: 2, bookId: '1', author: 'min', stars: 4, text: 'Slow start, strong finish.' },
    { id: 3, bookId: '3', author: 'yuri', stars: 5, text: 'Read it in one sitting.' },
  ],
})

export async function listReviews(bookId: string): Promise<Review[]> {
  return store.reviews.filter((r) => r.bookId === bookId)
}

export async function listRecentReviews(limit: number): Promise<Review[]> {
  return [...store.reviews].reverse().slice(0, limit)
}

export async function insertReview(input: Omit<Review, 'id'>): Promise<Review> {
  const review: Review = { id: store.nextId++, ...input }
  store.reviews.push(review)
  return review
}
