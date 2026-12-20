import { createFileRoute, notFound, useRouter } from '@tanstack/react-router'
import { fetchBook, postReview } from '#/lib/books.functions'

export const Route = createFileRoute('/books/$id')({
  loader: async ({ params }) => {
    const book = await fetchBook({ data: params.id })
    if (!book) throw notFound()
    return book
  },
  head: ({ loaderData }) => ({ meta: [{ title: `${loaderData?.title} - Bookshelf` }] }),
  component: BookPage,
})

function BookPage() {
  const book = Route.useLoaderData()
  const router = useRouter()
  return (
    <main>
      <h1>{book.title}</h1>
      <ul>{book.reviews.map((r) => <li key={r.id}>{r.text}</li>)}</ul>
      <form
        onSubmit={async (e) => {
          e.preventDefault()
          const text = String(new FormData(e.currentTarget).get('text'))
          await postReview({ data: { id: book.id, text } })
          await router.invalidate()
        }}
      >
        <input name="text" />
        <button>Add review</button>
      </form>
    </main>
  )
}
