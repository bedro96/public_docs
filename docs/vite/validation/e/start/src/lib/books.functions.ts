import { createServerFn } from '@tanstack/react-start'
import { getRequestHeader } from '@tanstack/react-start/server'
import { addReview, getBook, listBooks } from './books.server'

export const fetchBooks = createServerFn().handler(async () => listBooks())

export const fetchBook = createServerFn()
  .validator((id: string) => id)
  .handler(async ({ data: id }) => getBook(id))

export const postReview = createServerFn({ method: 'POST' })
  .validator((d: { id: string; text: string }) => d)
  .handler(async ({ data }) => {
    await addReview(data.id, data.text)
    return { ok: true }
  })

export const readSession = createServerFn().handler(async () => {
  const cookie = getRequestHeader('cookie') ?? ''
  const session = /(?:^|;\s*)session=([^;]+)/.exec(cookie)?.[1] ?? null
  return { session, secretLength: process.env.API_SECRET?.length ?? 0 }
})
