import { createFileRoute } from '@tanstack/react-router'
import { listBooks } from '#/lib/books.server'

export const Route = createFileRoute('/api/books')({
  server: {
    handlers: {
      GET: async () => Response.json(await listBooks()),
    },
  },
})
