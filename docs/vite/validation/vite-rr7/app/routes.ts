import { type RouteConfig, index, layout, route } from '@react-router/dev/routes'

// Explicit route table (framework mode also supports file-system conventions via @react-router/fs-routes).
export default [
  layout('routes/shell.tsx', [
    index('routes/home.tsx'),
    route('books/:id', 'routes/book.tsx'),
    route('about', 'routes/about.tsx'),
    route('login', 'routes/login.tsx'),
    route('admin', 'routes/admin.tsx'),
  ]),
  // resource routes: no default export -> no UI, just Request -> Response
  route('api/books', 'routes/api.books.ts'),
  route('api/books/:id', 'routes/api.book.ts'),
  route('api/config', 'routes/api.config.ts'),
] satisfies RouteConfig
