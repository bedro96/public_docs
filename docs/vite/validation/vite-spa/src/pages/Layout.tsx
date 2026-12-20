import { Link, NavLink, Outlet } from 'react-router'
import cover from '../assets/cover.png'

export function Layout() {
  return (
    <div className="shell">
      <header>
        <img src={cover} alt="Bookshelf cover" width={96} height={54} data-testid="cover" />
        <h1 data-testid="app-name">{import.meta.env.VITE_APP_NAME}</h1>
        <nav>
          <NavLink to="/" end>Books</NavLink>
          <NavLink to="/about">About</NavLink>
          <NavLink to="/admin">Admin</NavLink>
        </nav>
      </header>
      <main>
        <Outlet />
      </main>
      <footer>
        <Link to="/about">mode: {import.meta.env.MODE}</Link>
        {' · '}
        {/* API_SECRET is not VITE_-prefixed, so Vite never exposes it to client code */}
        <span data-testid="secret-in-client">{String(import.meta.env.API_SECRET)}</span>
      </footer>
    </div>
  )
}
