export type Review = { id: number; author: string; rating: number; text: string }

export type Book = {
  id: number
  title: string
  author: string
  year: number
  rating: number
  summary: string
}

export const books: Book[] = [
  { id: 1, title: 'The Pragmatic Bundler', author: 'Ada Lindqvist', year: 2019, rating: 4.6, summary: 'Why modules, graphs and caches decide how fast a build feels.' },
  { id: 2, title: 'Native ESM at Scale', author: 'Jun Park', year: 2021, rating: 4.4, summary: 'Serving thousands of modules straight to the browser.' },
  { id: 3, title: 'Server Components in Practice', author: 'Maya Okafor', year: 2024, rating: 4.7, summary: 'A field guide to the server/client boundary.' },
  { id: 4, title: 'Hydration Without Tears', author: 'Lars Eriksen', year: 2022, rating: 4.1, summary: 'Mismatches, Suspense and what the browser actually does.' },
  { id: 5, title: 'Routing by Convention', author: 'Sofia Reyes', year: 2023, rating: 4.3, summary: 'File-based routes compared with explicit route tables.' },
  { id: 6, title: 'Caching Is Hard', author: 'Noah Kim', year: 2025, rating: 4.8, summary: 'HTTP caches, data caches and the invalidation problem.' },
  { id: 7, title: 'TypeScript at the Edge', author: 'Hana Seo', year: 2020, rating: 3.9, summary: 'Types that survive runtime boundaries.' },
  { id: 8, title: 'The Plugin Handbook', author: 'Ivan Petrov', year: 2022, rating: 4.5, summary: 'resolveId, load, transform: the three verbs of a toolchain.' },
  { id: 9, title: 'Streaming HTML', author: 'Chloe Martin', year: 2024, rating: 4.2, summary: 'Flushing early, suspending late.' },
  { id: 10, title: 'Dev Server Internals', author: 'Tariq Aziz', year: 2023, rating: 4.0, summary: 'Module graphs, WebSockets and hot updates.' },
  { id: 11, title: 'Deploying Without Fear', author: 'Elena Rossi', year: 2021, rating: 3.8, summary: 'Static hosts, Node servers and everything in between.' },
  { id: 12, title: 'Tiny Apps, Big Ideas', author: 'Mateo Silva', year: 2026, rating: 4.9, summary: 'What a twelve-book shelf can teach about architecture.' },
]

const reviewsByBook: Record<number, Review[]> = {
  1: [{ id: 1, author: 'dana', rating: 5, text: 'Changed how I think about build graphs.' }],
  3: [
    { id: 1, author: 'minho', rating: 5, text: 'Clear on the boundary rules.' },
    { id: 2, author: 'priya', rating: 4, text: 'Wish it had more server action examples.' },
  ],
  6: [{ id: 1, author: 'omar', rating: 5, text: 'The invalidation chapter is gold.' }],
}

export const getBooks = () => books
export const getBook = (id: number) => books.find((b) => b.id === id)
export const getReviews = (id: number) => reviewsByBook[id] ?? []

export function addReview(id: number, review: Omit<Review, 'id'>): Review {
  const list = (reviewsByBook[id] ??= [])
  const created = { id: list.length + 1, ...review }
  list.push(created)
  return created
}

export async function getRelated(id: number): Promise<Book[]> {
  await new Promise((r) => setTimeout(r, 150)) // artificial latency so the streamed block arrives visibly later
  const i = books.findIndex((b) => b.id === id)
  return [1, 2, 3].map((k) => books[(i + k) % books.length])
}
