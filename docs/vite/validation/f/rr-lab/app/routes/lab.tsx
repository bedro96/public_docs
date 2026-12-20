import { Suspense, lazy, useEffect, useState } from 'react'
import { useLocation, useNavigate, useParams, useRevalidator, useSearchParams } from 'react-router'
import type { Route } from './+types/lab'

// next/dynamic(() => import('./Widget')) -> React.lazy + <Suspense>
const Widget = lazy(() => import('@/components/Widget'))

export const meta: Route.MetaFunction = () => [{ title: 'Hooks lab' }]

export function loader({ request }: Route.LoaderArgs) {
  return { host: request.headers.get('host'), ua: request.headers.get('user-agent') !== null } // headers()
}

// Navigation hooks that Next apps use, one-to-one (each result is rendered so a browser test can read it)
export default function Lab({ loaderData }: Route.ComponentProps) {
  const navigate = useNavigate() // useRouter().push / replace / back
  const { pathname } = useLocation() // usePathname()
  const [sp, setSp] = useSearchParams() // useSearchParams(): same name, but with a setter
  const { id } = useParams() // params (sync, not a Promise)
  const { revalidate } = useRevalidator() // router.refresh()
  const [mounted, setMounted] = useState(false) // next/dynamic({ ssr: false })
  useEffect(() => setMounted(true), [])

  return (
    <section>
      <h1>Hooks lab</h1>
      <p data-testid="pathname">{pathname}</p>
      <p data-testid="param-id">{id}</p>
      <p data-testid="q">{sp.get('q') ?? '(none)'}</p>
      <p data-testid="host">{String(loaderData.host)}</p>
      <button data-testid="push" onClick={() => navigate('/lab/2?q=pushed')}>push</button>
      <button data-testid="setq" onClick={() => setSp({ q: 'set' })}>setSearchParams</button>
      <button data-testid="replace" onClick={() => navigate('/about', { replace: true })}>replace</button>
      <button data-testid="refresh" onClick={() => revalidate()}>refresh</button>
      {mounted && (
        <Suspense fallback={<p>loading widget</p>}>
          <Widget />
        </Suspense>
      )}
    </section>
  )
}
