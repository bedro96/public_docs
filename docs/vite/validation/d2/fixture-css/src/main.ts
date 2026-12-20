import './tailwind.css'
import styles from './card.module.css'

const el = document.querySelector('#app')!
el.className = styles.card
el.textContent = `class=${styles.card}`
