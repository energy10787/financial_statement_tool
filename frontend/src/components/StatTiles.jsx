import { formatMoney } from '../format.js'

export default function StatTiles({ totals }) {
  const tiles = [
    ['Income', totals.income_cents],
    ['Spending', totals.spending_cents],
    ['Left over', totals.income_cents - totals.spending_cents],
  ]
  return (
    <dl className="tiles">
      {tiles.map(([label, cents]) => (
        <div className="card" key={label}>
          <dt>{label}</dt>
          <dd>{formatMoney(cents)}</dd>
        </div>
      ))}
    </dl>
  )
}
