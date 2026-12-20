import { Suspense } from 'react'
import type { Metadata } from 'next'
import { notFound } from 'next/navigation'
import { getBook, getBooks } from '@/lib/books'
import { Reviews } from '@/components/Reviews'
import { ReviewForm } from '@/components/ReviewForm'
import { LikeButton } from '@/components/LikeButton'

type Props = { params: Promise<{ id: string }> }

export async function generateStaticParams() {
  return (await getBooks()).map((b) => ({ id: b.id }))
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { id } = await params
  const book = await getBook(id)
  return { title: book?.title ?? 'Not found' }
}

// `params` is runtime data for the navigation shell: reading it inside <Suspense> keeps the
// instant-navigation validation (dev, partialPrefetching) quiet; with generateStaticParams it is still prerendered.
export default function BookPage({ params }: Props) {
  return (
    <Suspense fallback={<p className="muted">Loading book...</p>}>
      <BookDetails params={params} />
    </Suspense>
  )
}

async function BookDetails({ params }: Props) {
  const { id } = await params
  const book = await getBook(id)
  if (!book) notFound()

  return (
    <article>
      <h1>{book.title}</h1>
      <p className="muted">
        {book.author}, {book.year}, rating {book.rating.toFixed(1)}
      </p>
      <p>{book.blurb}</p>
      <LikeButton bookTitle={book.title} />
      <Suspense fallback={<p>Loading reviews...</p>}>
        <Reviews bookId={book.id} />
      </Suspense>
      <ReviewForm bookId={book.id} />
    </article>
  )
}
