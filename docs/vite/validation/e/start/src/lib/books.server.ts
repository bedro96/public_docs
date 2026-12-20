export type Review = { id: number; text: string };
export type Book = { id: string; title: string; author: string; year: number; reviews: Review[] };

const books: Book[] = [
  { id: "1", title: "Dune", author: "Frank Herbert", year: 1965, reviews: [{ id: 1, text: "Classic" }] },
  { id: "2", title: "Neuromancer", author: "William Gibson", year: 1984, reviews: [] },
];

export async function listBooks() { return books; }
export async function getBook(id: string) { return books.find((b) => b.id === id) ?? null; }
export async function addReview(id: string, text: string) {
  const b = books.find((x) => x.id === id);
  if (b) b.reviews.push({ id: b.reviews.length + 1, text });
}
