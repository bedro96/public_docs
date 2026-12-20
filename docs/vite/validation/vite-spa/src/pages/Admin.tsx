import { useQuery } from '@tanstack/react-query'
import { fetchBooks } from '../lib/api.ts'

export function Component() {
  const { data } = useQuery({ queryKey: ['books'], queryFn: fetchBooks })
  const avg = data ? data.reduce((s, b) => s + b.rating, 0) / data.length : 0
  return (
    <section>
      <h2 data-testid="admin-title">Admin</h2>
      <p>Books: {data?.length ?? '…'} · average rating {avg.toFixed(2)}</p>
    </section>
  )
}
