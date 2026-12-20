import { greet } from './a.ts'
import { createElement } from 'react'
import { chunk } from 'lodash-es'
import ext from '../../shared/ext.ts'

const el = createElement('p', null, `${greet()} ${ext} ${chunk([1, 2, 3, 4], 2).length}`)
const app = document.getElementById('app')!
app.append(String(el.type))

// dynamic imports: each becomes its own chunk in `vite build` (referenced from code that runs, so not tree-shaken)
app.addEventListener('click', async () => {
  const [{ lazy }, { lazy2 }] = await Promise.all([import('./lazy.ts'), import('./lazy2.ts')])
  app.append(String(lazy + lazy2))
})
