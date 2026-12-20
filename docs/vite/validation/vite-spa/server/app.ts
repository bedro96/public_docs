import { Hono } from 'hono'
import { books, reviewsByBook, type Review } from './books.ts'

// Server-side only. `env` comes from loadEnv(mode, root, '') in vite.config.ts,
// so it contains EVERY variable from .env, not only VITE_* ones.
export function createApi(env: Record<string, string>) {
  const app = new Hono().basePath('/api')

  app.get('/books', (c) => c.json(books))

  app.get('/books/:id', (c) => {
    const id = Number(c.req.param('id'))
    const book = books.find((b) => b.id === id)
    if (!book) return c.json({ error: 'not found' }, 404)
    return c.json({ book, reviews: reviewsByBook[id] ?? [] })
  })

  app.post('/books/:id/reviews', async (c) => {
    const id = Number(c.req.param('id'))
    if (!books.some((b) => b.id === id)) return c.json({ error: 'not found' }, 404)
    const body = await c.req.json<Partial<Review>>()
    if (!body.author || !body.text) return c.json({ error: 'author and text required' }, 400)
    const list = (reviewsByBook[id] ??= [])
    const review: Review = {
      id: list.length + 1,
      author: String(body.author).slice(0, 40),
      rating: Math.min(5, Math.max(1, Number(body.rating) || 5)),
      text: String(body.text).slice(0, 280),
    }
    list.push(review)
    return c.json(review, 201)
  })

  // Proves the server can read a secret that the browser bundle never sees.
  app.get('/config', (c) => c.json({ secretConfigured: Boolean(env.API_SECRET) }))

  return app
}
