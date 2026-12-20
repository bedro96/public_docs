import { getBooks } from '~/lib/books.server'

// Resource route: no default export, so there is no React component, only a Request -> Response handler.
export function loader() {
  return Response.json(getBooks())
}
