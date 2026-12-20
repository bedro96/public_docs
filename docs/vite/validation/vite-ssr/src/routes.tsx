import { redirect, type ActionFunctionArgs, type LoaderFunctionArgs, type RouteObject } from 'react-router'
import { Layout } from './pages/Layout.tsx'
import { Home } from './pages/Home.tsx'
import { BookDetail } from './pages/BookDetail.tsx'
import { About } from './pages/About.tsx'
import { Login } from './pages/Login.tsx'
import { Admin } from './pages/Admin.tsx'
import { getBook, getBooks, postReview } from './lib/data.ts'
import { SESSION_COOKIE } from './lib/session.ts'

// Runs on the server for the first request and in the browser for client navigations.
function requireSession({ request }: LoaderFunctionArgs) {
  const cookie = import.meta.env.SSR ? (request.headers.get('cookie') ?? '') : document.cookie
  if (!cookie.split(/;\s*/).includes(SESSION_COOKIE)) throw redirect('/login')
  return null
}

async function addReview({ request, params }: ActionFunctionArgs) {
  const form = await request.formData()
  await postReview(params.id!, {
    author: String(form.get('author')),
    rating: Number(form.get('rating') ?? 5),
    text: String(form.get('text')),
  })
  return redirect(new URL(request.url).pathname) // loaders re-run -> list updates
}

export const routes: RouteObject[] = [
  {
    path: '/',
    Component: Layout,
    children: [
      { index: true, Component: Home, loader: () => getBooks() },
      { path: 'books/:id', Component: BookDetail, loader: ({ params }) => getBook(params.id!), action: addReview },
      { path: 'about', Component: About },
      { path: 'login', Component: Login },
      { path: 'admin', Component: Admin, loader: requireSession },
    ],
  },
]
