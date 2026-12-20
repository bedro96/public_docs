import { createFileRoute, redirect } from '@tanstack/react-router'
import { readSession } from '#/lib/books.functions'

export const Route = createFileRoute('/admin')({
  beforeLoad: async () => {
    const s = await readSession()
    if (!s.session) throw redirect({ to: '/login' })
    return s
  },
  component: () => {
    const { session, secretLength } = Route.useRouteContext()
    return <p>admin ok: {session} / secret length {secretLength}</p>
  },
})
