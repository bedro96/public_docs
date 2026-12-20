import { useQuery } from '@tanstack/react-query'
import { fetchBooks } from '../lib/api.ts'
import { BookCard } from './BookCard.tsx'

export function Home() {
  const { data, isPending, error } = useQuery({ queryKey: ['books'], queryFn: fetchBooks })
  if (isPending) return <p>Loading…</p>
  if (error) return <p role="alert">Failed: {error.message}</p>
  return (
    <>
      <h2>Books ({data.length})</h2>
      <ul className="book-list">
        {data.map((b) => (
          <BookCard key={b.id} book={b} />
        ))}
      </ul>
    </>
  )
}
