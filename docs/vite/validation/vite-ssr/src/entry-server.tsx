import { StrictMode } from 'react'
import { renderToPipeableStream } from 'react-dom/server'
import { createStaticHandler, createStaticRouter, StaticRouterProvider } from 'react-router'
import { routes } from './routes.tsx'
import { handleApi } from './server/api.ts'

export { handleApi }

const handler = createStaticHandler(routes)

export type RenderResult =
  | { kind: 'response'; response: Response }
  | { kind: 'stream'; status: number; pipe: (dest: NodeJS.WritableStream) => void; abort: () => void }

// Runs loaders/actions on the server, then streams HTML as soon as the shell is ready.
export async function render(request: Request): Promise<RenderResult> {
  const context = await handler.query(request)
  if (context instanceof Response) return { kind: 'response', response: context }

  const router = createStaticRouter(handler.dataRoutes, context)
  return new Promise((resolve, reject) => {
    const { pipe, abort } = renderToPipeableStream(
      <StrictMode>
        {/* hydrate=true inlines window.__staticRouterHydrationData (the serialized loader data) */}
        <StaticRouterProvider router={router} context={context} />
      </StrictMode>,
      {
        onShellReady: () => resolve({ kind: 'stream', status: context.statusCode, pipe, abort }),
        onShellError: reject,
        onError: (err) => console.error('[ssr] render error:', err),
      },
    )
    setTimeout(abort, 10_000)
  })
}
