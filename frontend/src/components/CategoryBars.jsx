import { formatMoney } from '../format.js'

export default function CategoryBars({ categories }) {
  if (categories.length === 0) return <p className="muted">No spending yet.</p>
  const largest = Math.max(...categories.map((item) => item.spending_cents), 1)
  return (
    <ul className="category-bars">
      {categories.map(({ category, spending_cents: cents }) => (
        <li key={category}>
          <span>{category}</span>
          {/* A category can be negative when refunds exceed purchases, so clamp the bar. */}
          <span className="track">
            <span className="bar" style={{ width: `${(Math.max(cents, 0) / largest) * 100}%` }} />
          </span>
          <span className="number">{formatMoney(cents)}</span>
        </li>
      ))}
    </ul>
  )
}
