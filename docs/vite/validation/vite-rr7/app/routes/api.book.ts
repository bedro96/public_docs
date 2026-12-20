import type { Route } from './+types/api.book'
import { addReview, getBook, getRelated, getReviews } from '~/lib/books.server'

export function loader({ params, request }: Route.LoaderArgs) {
  const book = getBook(Number(params.id))
  if (!book) return Response.json({ error: 'not found' }, { status: 404 })
  if (new URL(request.url).searchParams.has('related')) return getRelated(book.id).then((r) => Response.json(r))
  return Response.json({ book, reviews: getReviews(book.id) })
}

// A resource route can also take mutations (POST /api/books/:id with JSON) from non-browser clients.
export async function action({ params, request }: Route.ActionArgs) {
  const body = (await request.json()) as { author: string; rating: number; text: string }
  return Response.json(addReview(Number(params.id), body), { status: 201 })
}
