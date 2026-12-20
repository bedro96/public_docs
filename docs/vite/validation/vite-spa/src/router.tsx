import { createBrowserRouter, redirect } from 'react-router'
import { Layout } from './pages/Layout.tsx'
import { Home } from './pages/Home.tsx'
import { BookDetail } from './pages/BookDetail.tsx'
import { About } from './pages/About.tsx'
import { Login } from './pages/Login.tsx'
import { SESSION_COOKIE } from './lib/session.ts'

// Client-side guard. It protects the UI only: the real boundary is the API.
function requireSession() {
  const ok = document.cookie.split('; ').includes(SESSION_COOKIE)
  if (!ok) throw redirect('/login')
  return null
}

export const router = createBrowserRouter([
  {
    path: '/',
    Component: Layout,
    children: [
      { index: true, Component: Home },
      { path: 'books/:id', Component: BookDetail },
      { path: 'about', Component: About },
      { path: 'login', Component: Login },
      // dynamic import(): Admin becomes its own chunk, fetched on first visit
      { path: 'admin', loader: requireSession, lazy: () => import('./pages/Admin.tsx') },
    ],
  },
])
