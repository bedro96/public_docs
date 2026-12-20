import { books, related, reviewsByBook, type Review } from './books.ts'

export type ApiResult = { status: number; json: unknown }

// Framework-agnostic API: (method, path, body) -> {status, json}. server.js adapts it to Express.
export function handleApi(method: string, pathname: string, body: unknown): ApiResult | null {
  const m = /^\/api\/books(?:\/(\d+))?(?:\/(reviews|related))?\/?$/.exec(pathname)
  if (pathname === '/api/config' && method === 'GET') {
    return { status: 200, json: { secretConfigured: Boolean(process.env.API_SECRET) } }
  }
  if (!m) return null
  const id = m[1] ? Number(m[1]) : undefined
  const sub = m[2]
  if (id === undefined) return method === 'GET' ? { status: 200, json: books } : null
  const book = books.find((b) => b.id === id)
  if (!book) return { status: 404, json: { error: 'not found' } }
  if (!sub && method === 'GET') return { status: 200, json: { book, reviews: reviewsByBook[id] ?? [] } }
  if (sub === 'related' && method === 'GET') return { status: 200, json: related(id) }
  if (sub === 'reviews' && method === 'POST') {
    const b = (body ?? {}) as Partial<Review>
    if (!b.author || !b.text) return { status: 400, json: { error: 'author and text required' } }
    const list = (reviewsByBook[id] ??= [])
    const review: Review = {
      id: list.length + 1,
      author: String(b.author).slice(0, 40),
      rating: Math.min(5, Math.max(1, Number(b.rating) || 5)),
      text: String(b.text).slice(0, 280),
    }
    list.push(review)
    return { status: 201, json: review }
  }
  return null
}
