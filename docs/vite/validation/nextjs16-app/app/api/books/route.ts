import { getBooks } from '@/lib/books'
import { sign } from '@/lib/secret'

export async function GET() {
  const books = await getBooks()
  return Response.json(
    { count: books.length, books },
    { headers: { 'x-books-signature': sign(`books:${books.length}`) } },
  )
}
