import { createElement, type ReactNode } from 'react'

interface Item { id: number; label?: string }
type Props = { items: Item[] }

export function App({ items }: Props): ReactNode {
  const first = items[0]?.label ?? 'none'
  return (
    <ul>
      {items.map((i) => <li key={i.id}>{i.label}</li>)}
      <li>{first}</li>
    </ul>
  )
}

export class Counter {
  static #count = 0
  static { Counter.#count += 1 }
  static get count() { return Counter.#count }
}

export const el = createElement(App, { items: [{ id: 1 }] })
