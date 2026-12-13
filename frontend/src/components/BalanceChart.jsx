import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import {
  formatAxisMoney,
  formatFullDate,
  formatMoney,
  formatShortMonth,
  toTime,
} from '../format.js'

const COLOR_COUNT = 8
const MAX_TICKS = 8
const EDGE = 10 * 24 * 60 * 60 * 1000 // ten days of room, so end points are not cut off

export default function BalanceChart({ history, accounts, selectedId }) {
  // Colors follow the position among all accounts, so that filtering does not change them.
  const accountLines = accounts.map(({ id, name }, index) => ({
    key: String(id),
    name,
    color: index < COLOR_COUNT ? `var(--series-${index + 1})` : 'var(--text-secondary)',
  }))
  const total = { key: 'total', name: 'Total', color: 'var(--text-primary)' }
  const lines = selectedId
    ? accountLines.filter((line) => line.key === selectedId)
    : accounts.length > 1
      ? [total, ...accountLines]
      : accountLines

  const points = history
    .map((point) => ({
      date: point.date,
      time: toTime(point.date),
      older: point.older_account_ids.map((id) => accounts.find((item) => item.id === id)?.name),
      total: point.total_cents,
      ...point.balances,
    }))
    .filter((point) => lines.some(({ key }) => point[key] != null))
  if (points.length === 0) return <p className="muted">No balances yet.</p>

  const showsTotal = lines.includes(total)
  return (
    <>
      <p className="muted">
        Each dot is the balance on a statement. Balances between statements are not known.
        {showsTotal && ' The total uses the last known balance of accounts without a newer one.'}
        {showsTotal &&
          points[0].total == null &&
          ' It starts once every account has a balance.'}
      </p>
      <ResponsiveContainer width="100%" height={320}>
        <LineChart data={points} margin={{ top: 8, right: 8, bottom: 0, left: 16 }}>
          <CartesianGrid vertical={false} stroke="var(--grid)" />
          <XAxis
            dataKey="time"
            type="number"
            scale="time"
            domain={[points[0].time - EDGE, points.at(-1).time + EDGE]}
            ticks={monthTicks(points[0].time - EDGE, points.at(-1).time + EDGE)}
            tickFormatter={formatTick}
            stroke="var(--axis)"
            tick={{ fill: 'var(--text-secondary)', fontSize: 12 }}
            tickLine={false}
          />
          <YAxis
            tickFormatter={formatAxisMoney}
            width={72}
            axisLine={false}
            tick={{ fill: 'var(--text-secondary)', fontSize: 12 }}
            tickLine={false}
          />
          <Tooltip content={<BalanceTooltip showsTotal={showsTotal} />} cursor={{ stroke: 'var(--axis)' }} />
          {lines.length > 1 && (
            <Legend
              itemSorter={null}
              formatter={(name) => <span className="legend-label">{name}</span>}
            />
          )}
          {lines.map(({ key, name, color }) => (
            <Line
              key={key}
              dataKey={key}
              name={name}
              stroke={color}
              strokeWidth={2}
              dot={{ r: 4, fill: color, stroke: 'var(--surface)', strokeWidth: 2 }}
              activeDot={{ r: 6 }}
              connectNulls
              isAnimationActive={false}
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
      <details>
        <summary>Show as a table</summary>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Date</th>
                {lines.map(({ key, name }) => (
                  <th key={key} className="number">
                    {name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {points.map((point) => (
                <tr key={point.date}>
                  <td>{formatFullDate(point.date)}</td>
                  {lines.map(({ key }) => (
                    <td key={key} className="number">
                      {point[key] == null ? '–' : formatMoney(point[key])}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </>
  )
}

const formatTick = (time) => {
  const date = new Date(time)
  return formatShortMonth(`${date.getFullYear()}-${date.getMonth() + 1}`)
}

// The first day of every month in the range, or of every few months if it is long.
function monthTicks(start, end) {
  const first = new Date(start)
  const ticks = []
  for (let month = first.getMonth() + 1; ; month += 1) {
    const time = new Date(first.getFullYear(), month, 1).getTime()
    if (time > end) break
    ticks.push(time)
  }
  const step = Math.ceil(ticks.length / MAX_TICKS)
  return ticks.filter((_, index) => index % step === 0)
}

function BalanceTooltip({ active, payload, showsTotal }) {
  if (!active || !payload?.length) return null
  const { date, older } = payload[0].payload
  return (
    <div className="tooltip">
      <div>{formatFullDate(date)}</div>
      {payload
        .filter(({ value }) => value != null)
        .map(({ dataKey, name, value, color }) => (
          <div key={dataKey} className="tooltip-row">
            <span className="line-key" style={{ background: color }} />
            <strong>{formatMoney(value)}</strong> {name}
          </div>
        ))}
      {showsTotal && older.length > 0 && <div>The total uses an older balance for {older.join(', ')}.</div>}
    </div>
  )
}
