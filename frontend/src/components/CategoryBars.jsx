import { formatMoney, formatShare } from '../format.js'

export default function CategoryBars({ categories, selected, onSelect }) {
  if (categories.length === 0) return <p className="muted">No spending yet.</p>
  const largest = Math.max(...categories.map((item) => item.spending_cents), 1)
  const total = categories.reduce((sum, item) => sum + item.spending_cents, 0)
  return (
    <ul className="category-bars">
      {categories.map(({ category, spending_cents: cents }) => (
        <li key={category}>
          <button
            aria-pressed={category === selected}
            title={`Show the ${category} transactions`}
            onClick={() => onSelect(category === selected ? '' : category)}
          >
            <span>{category}</span>
            <span className="track">
              <span className="bar" style={{ width: `${(cents / largest) * 100}%` }} />
            </span>
            <span className="number">{formatMoney(cents)}</span>
            <span className="number muted">{formatShare(cents / total)}</span>
          </button>
        </li>
      ))}
    </ul>
  )
}
