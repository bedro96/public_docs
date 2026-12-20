// Server guard: routes.tsx throws redirect('/login') from the loader when the cookie is missing.
export function Admin() {
  return (
    <section>
      <h2 data-testid="admin-title">Admin</h2>
      <p>Rendered only for requests carrying the session cookie.</p>
    </section>
  )
}
