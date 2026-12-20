declare const __APP_VERSION__: string

console.log(import.meta.env.VITE_PUBLIC, import.meta.env.SECRET_KEY, __APP_VERSION__)
export const keys = Object.keys(import.meta.env)
export const version = __APP_VERSION__
