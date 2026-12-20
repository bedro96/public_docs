export const value = 1 // edit marker: v1

if (import.meta.hot) {
  import.meta.hot.accept() // self-accepting module: it is its own HMR boundary
}
