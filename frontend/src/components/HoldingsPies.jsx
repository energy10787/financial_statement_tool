import { Pie, PieChart, Tooltip } from 'recharts'
import { formatFullDate, formatMoney, formatShare } from '../format.js'

const MAX_SLICES = 8 // one for each chart color
const SIZE = 168

export default function HoldingsPies({ accounts, holdings }) {
  const pies = accounts
    .map((account) => ({
      ...account,
      slices: toSlices(holdings.filter((item) => item.account_id === account.id)),
    }))
    .filter(({ slices }) => slices.length > 0)
  if (pies.length === 0) return <p className="muted">No holdings yet.</p>

  return (
    <>
      <p className="muted">
        From each account’s latest statement. Colors are separate for each account.
      </p>
      <div className="pies">
        {pies.map(({ id, name, asOf, slices }) => (
          <figure key={id} className="pie">
            <figcaption>
              <h3>{name}</h3>
              <span className="muted">
                {formatMoney(slices.reduce((sum, slice) => sum + slice.value, 0))} on{' '}
                {formatFullDate(asOf)}
              </span>
            </figcaption>
            <PieChart width={SIZE} height={SIZE} accessibilityLayer={false} aria-hidden="true">
              <Pie
                data={slices}
                dataKey="value"
                nameKey="label"
                outerRadius="100%"
                startAngle={90}
                endAngle={-270}
                stroke="var(--surface)"
                strokeWidth={slices.length > 1 ? 2 : 0}
                isAnimationActive={false}
              />
              <Tooltip content={<SliceTooltip />} wrapperStyle={{ zIndex: 1 }} />
            </PieChart>
            <ul>
              {slices.map(({ key, label, name: fullName, fill, share }) => (
                <li key={key} title={fullName}>
                  <span className="swatch" style={{ background: fill }} />
                  <span className="pie-label">{label}</span>
                  <span className="number">{formatSlice(share)}</span>
                </li>
              ))}
            </ul>
          </figure>
        ))}
      </div>
    </>
  )
}

// Largest first. With more holdings than colors, the smallest ones are combined.
function toSlices(holdings) {
  const sorted = holdings
    .filter((item) => item.value_cents > 0)
    .toSorted((a, b) => b.value_cents - a.value_cents)
  const total = sorted.reduce((sum, item) => sum + item.value_cents, 0)
  const shown = sorted.length > MAX_SLICES ? sorted.slice(0, MAX_SLICES - 1) : sorted
  const rest = sorted.slice(shown.length)

  const slices = shown.map((item, index) => ({
    key: item.id,
    label: item.symbol || item.name,
    name: item.name,
    value: item.value_cents,
    fill: `var(--series-${index + 1})`,
  }))
  if (rest.length > 0) {
    slices.push({
      key: 'other',
      label: `${rest.length} others`,
      name: rest.map((item) => item.symbol || item.name).join(', '),
      value: rest.reduce((sum, item) => sum + item.value_cents, 0),
      fill: 'var(--axis)',
    })
  }
  return slices.map((slice) => ({ ...slice, share: slice.value / total }))
}

const formatSlice = (share) => (share < 0.005 ? '<1%' : formatShare(share))

function SliceTooltip({ active, payload }) {
  if (!active || !payload?.length) return null
  const { name, value, share, fill } = payload[0].payload
  return (
    <div className="tooltip pie-tooltip">
      <div className="tooltip-row">
        <span className="swatch" style={{ background: fill }} />
        <strong>{formatMoney(value)}</strong> {formatSlice(share)}
      </div>
      <div>{name}</div>
    </div>
  )
}
