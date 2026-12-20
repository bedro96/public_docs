'use server'

import { cookies } from 'next/headers'
import { redirect } from 'next/navigation'
import { revalidateTag, updateTag } from 'next/cache'
import { getBook } from '@/lib/books'
import { insertReview } from '@/lib/reviews'
import { sign } from '@/lib/secret'

export type ReviewState = { ok: boolean; message: string }

export async function addReview(_prev: ReviewState, formData: FormData): Promise<ReviewState> {
  const bookId = String(formData.get('bookId') ?? '')
  const author = String(formData.get('author') ?? '').trim()
  const text = String(formData.get('text') ?? '').trim()
  const stars = Number(formData.get('stars'))

  if (!(await getBook(bookId))) return { ok: false, message: 'Unknown book' }
  if (!author || !text || !Number.isInteger(stars) || stars < 1 || stars > 5) {
    return { ok: false, message: 'Author, text and 1-5 stars are required' }
  }

  await insertReview({ bookId, author, stars, text })

  // Read-your-own-writes: expire this book's reviews now, so the re-render that
  // comes back with the action response already contains the new review.
  updateTag(`reviews-${bookId}`)
  // Stale-while-revalidate: the home page widget may serve stale data once.
  revalidateTag('recent-reviews', 'max')

  return { ok: true, message: 'Thanks for your review!' }
}

export async function login(formData: FormData) {
  const user = String(formData.get('user') ?? '')
  if (!user) redirect('/login')
  const jar = await cookies()
  jar.set('session', sign(`admin:${user}`), { httpOnly: true, sameSite: 'lax', path: '/' })
  redirect('/admin')
}

export async function logout() {
  const jar = await cookies()
  jar.delete('session')
  redirect('/login')
}
