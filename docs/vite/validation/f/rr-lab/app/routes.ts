import { type RouteConfig, index, layout, route } from '@react-router/dev/routes'

// app/ directory tree (Next) -> explicit route table (React Router framework mode)
export default [
  layout('routes/shell.tsx', [
    index('routes/home.tsx'),
    route('books/:id', 'routes/book.tsx'),
    route('about', 'routes/about.tsx'),
    route('login', 'routes/login.tsx'),
    route('admin', 'routes/admin.tsx'),
    route('lab/:id', 'routes/lab.tsx'),
  ]),
  route('logout', 'routes/logout.ts'),
  route('api/books', 'routes/api.books.ts'),
] satisfies RouteConfig
