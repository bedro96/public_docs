import { Link, Outlet } from 'react-router'

// layout.tsx of Next: nav + <main>; <html>/<head> now live in root.tsx
export default function Shell() {
  return (
    <>
      <nav className="site-nav">
        <strong>{import.meta.env.VITE_APP_NAME}</strong>
        <Link to="/">Books</Link>
        <Link to="/about">About</Link>
        <Link to="/admin">Admin</Link>
      </nav>
      <main className="container">
        <Outlet />
      </main>
    </>
  )
}
