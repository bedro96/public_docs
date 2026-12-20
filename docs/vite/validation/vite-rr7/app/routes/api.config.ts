// Proves the server can read a non-VITE_ variable while the client bundle never contains it.
export function loader() {
  return Response.json({ secretConfigured: Boolean(process.env.API_SECRET), mode: process.env.NODE_ENV })
}
