export type Book = {
  id: string
  title: string
  author: string
  year: number
  rating: number
  blurb: string
}

const BOOKS: Book[] = [
  { id: '1', title: 'The Salt Cartographer', author: 'Mira Okonkwo', year: 2019, rating: 4.6, blurb: 'A mapmaker charts coastlines that only exist at low tide.' },
  { id: '2', title: 'Quiet Machines', author: 'Jonas Albrecht', year: 2021, rating: 4.2, blurb: 'Essays on the sounds that factories make when nobody listens.' },
  { id: '3', title: 'Paper Lanterns Over Busan', author: 'Han Seo-yeon', year: 2017, rating: 4.8, blurb: 'Three generations share one rooftop during a festival night.' },
  { id: '4', title: 'A Field Guide to Static', author: 'Priya Venkataraman', year: 2023, rating: 3.9, blurb: 'A radio engineer catalogs interference as if it were birdsong.' },
  { id: '5', title: 'The Long Midsummer', author: 'Elsa Lindqvist', year: 2015, rating: 4.4, blurb: 'The sun refuses to set over a small northern town.' },
  { id: '6', title: 'Brass & Borrowed Time', author: 'Tomás Herrera', year: 2020, rating: 4.1, blurb: 'A clockmaker owes the same hour to three different customers.' },
  { id: '7', title: 'Ledger of Small Mercies', author: 'Amara Diallo', year: 2022, rating: 4.7, blurb: 'An accountant records kindnesses that never appear on any balance sheet.' },
  { id: '8', title: 'The Orchard Protocol', author: 'Kenji Watanabe', year: 2018, rating: 3.7, blurb: 'A thriller about apple trees, satellites and a missing agronomist.' },
  { id: '9', title: 'Winter Rail', author: 'Olga Petrova', year: 2016, rating: 4.3, blurb: 'Eleven strangers, one stalled train, four days of snow.' },
  { id: '10', title: 'Hollow Tide', author: 'Fionn MacRae', year: 2024, rating: 4.0, blurb: 'A lighthouse keeper inherits a debt that rises with the sea.' },
  { id: '11', title: 'Recipes for the Unremembered', author: 'Lucía Fernández', year: 2014, rating: 4.9, blurb: 'A cookbook assembled from dishes only dreamed about.' },
  { id: '12', title: 'Gradient', author: 'Noah Eriksen', year: 2025, rating: 3.8, blurb: 'A painter and a neural network disagree about the color grey.' },
]

export async function getBooks(): Promise<Book[]> {
  return BOOKS
}

export async function getBook(id: string): Promise<Book | undefined> {
  return BOOKS.find((b) => b.id === id)
}
