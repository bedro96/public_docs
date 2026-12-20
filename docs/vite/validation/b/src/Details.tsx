import { sortBy } from 'lodash-es'
import { books } from './books.ts'

export default function Details() {
  return (
    <ol>
      {sortBy(books, 'rating').map((b) => (
        <li key={b.id}>{b.title}</li>
      ))}
    </ol>
  )
}
