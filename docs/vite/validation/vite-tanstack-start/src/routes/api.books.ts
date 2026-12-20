import { createFileRoute } from '@tanstack/react-router'
import { getBooks } from '~/server/books'

// Server route: a plain HTTP handler living in the file-route tree (no component).
export const Route = createFileRoute('/api/books')({
  server: {
    handlers: {
      GET: async () => Response.json(getBooks()),
    },
  },
})
