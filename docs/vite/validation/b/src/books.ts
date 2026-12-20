export interface Book {
  id: number
  title: string
  author: string
  year: number
  rating: number
}

export const books: Book[] = [
  { id: 1, title: 'The Pragmatic Shelf', author: 'A. Reader', year: 2019, rating: 4.4 },
  { id: 2, title: 'Modules All the Way Down', author: 'B. Bundler', year: 2021, rating: 4.1 },
  { id: 3, title: 'Hot Updates', author: 'C. Socket', year: 2023, rating: 4.7 },
]
