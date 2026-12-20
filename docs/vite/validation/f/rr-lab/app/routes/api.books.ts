import { getBooks } from '@/lib/books'
import { sign } from '@/lib/secret.server'

// route.ts GET -> resource route: no default export, just Request -> Response
export async function loader() {
  const books = await getBooks()
  return Response.json(
    { count: books.length, books },
    {
      headers: {
        'x-books-signature': sign(`books:${books.length}`),
        'Cache-Control': 'public, s-maxage=60',
      },
    },
  )
}
