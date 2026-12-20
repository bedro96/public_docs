import { Link, createFileRoute } from '@tanstack/react-router'
import { fetchBooks } from '#/lib/books.functions'

export const Route = createFileRoute('/')({
  loader: () => fetchBooks(),
  component: Home,
})

function Home() {
  const books = Route.useLoaderData()
  return (
    <ul>
      {books.map((b) => (
        <li key={b.id}>
          <Link to="/books/$id" params={{ id: b.id }}>{b.title}</Link>
        </li>
      ))}
    </ul>
  )
}
