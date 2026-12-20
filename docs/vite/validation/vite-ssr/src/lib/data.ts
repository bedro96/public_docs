import type { Book, Review } from '../server/books.ts'

export type { Book, Review }

const json = async <T,>(res: Response): Promise<T> => {
  if (!res.ok) throw new Response('error', { status: res.status })
  return res.json() as Promise<T>
}

// import.meta.env.SSR is replaced statically, so the server-only branch (and the
// dynamic import of the data module) is removed from the client bundle.
export async function getBooks(): Promise<Book[]> {
  if (import.meta.env.SSR) return (await import('../server/books.ts')).books
  return fetch('/api/books').then(json<Book[]>)
}

export async function getBook(id: string): Promise<{ book: Book; reviews: Review[] }> {
  if (import.meta.env.SSR) {
    const m = await import('../server/books.ts')
    const book = m.books.find((b) => b.id === Number(id))
    if (!book) throw new Response('Not found', { status: 404 })
    return { book, reviews: m.reviewsByBook[book.id] ?? [] }
  }
  return fetch(`/api/books/${id}`).then(json<{ book: Book; reviews: Review[] }>)
}

export async function postReview(id: string, review: Omit<Review, 'id'>): Promise<void> {
  if (import.meta.env.SSR) {
    const m = await import('../server/api.ts')
    m.handleApi('POST', `/api/books/${id}/reviews`, review)
    return
  }
  await fetch(`/api/books/${id}/reviews`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(review),
  }).then(json<Review>)
}

// use() needs a stable promise, so cache one per id. On the server the entry expires
// after 2 s so every page view pays the (artificial) 150 ms and streams in late.
const relatedCache = new Map<string, Promise<Book[]>>()
export function getRelated(id: string): Promise<Book[]> {
  let p = relatedCache.get(id)
  if (!p) {
    if (import.meta.env.SSR) {
      p = import('../server/books.ts').then(async (m) => {
        await new Promise((r) => setTimeout(r, 150))
        return m.related(Number(id))
      })
      setTimeout(() => relatedCache.delete(id), 2000).unref()
    } else {
      p = fetch(`/api/books/${id}/related`).then(json<Book[]>)
    }
    relatedCache.set(id, p)
  }
  return p
}
