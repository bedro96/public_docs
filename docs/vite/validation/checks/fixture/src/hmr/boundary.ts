import { inner } from './inner.ts'

export const outer = inner

if (import.meta.hot) {
  import.meta.hot.accept('./inner.ts', () => {}) // accepts updates of its dependency
}
