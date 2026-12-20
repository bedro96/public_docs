import { createServerFn } from '@tanstack/react-start'
import { getCookie, setCookie } from '@tanstack/react-start/server'
import { addReview, getBook, getBooks, getReviews } from './books'

// createServerFn: the handler body only exists in the server (ssr environment) bundle. In the browser bundle the call
// is replaced by a fetch to an auto-generated RPC endpoint (/_serverFn/<id>).
export const fetchBooks = createServerFn({ method: 'GET' }).handler(async () => getBooks())

export const fetchBook = createServerFn({ method: 'GET' })
  .validator((id: number) => id) // the builder method is named `validator` in the installed @tanstack/start-client-core (`inputValidator` does not exist there)
  .handler(async ({ data: id }) => {
    const book = getBook(id)
    if (!book) return null
    return { book, reviews: getReviews(id) }
  })

export const postReview = createServerFn({ method: 'POST' })
  .validator((d: { id: number; author: string; rating: number; text: string }) => d)
  .handler(async ({ data }) => addReview(data.id, { author: data.author, rating: data.rating, text: data.text }))

export const checkSession = createServerFn({ method: 'GET' }).handler(async () => getCookie('bookshelf_session') === 'demo')

export const login = createServerFn({ method: 'POST' }).handler(async () => {
  setCookie('bookshelf_session', 'demo', { path: '/', httpOnly: true, sameSite: 'lax' })
  return { ok: true }
})
