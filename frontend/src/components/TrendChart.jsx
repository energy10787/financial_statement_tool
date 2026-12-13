import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { formatAxisMoney, formatMoney, formatMonth, formatShortMonth } from '../format.js'

const SERIES = [
  { key: 'income_cents', name: 'Income', color: 'var(--series-1)' },
  { key: 'spending_cents', name: 'Spending', color: 'var(--series-2)' },
]

export default function TrendChart({ trend }) {
  if (trend.length === 0) return <p className="muted">No transactions yet.</p>
  return (
    <>
      <ResponsiveContainer width="100%" height={280}>
        <BarChart data={trend} barGap={2} margin={{ top: 8, right: 0, bottom: 0, left: 8 }}>
          <CartesianGrid vertical={false} stroke="var(--grid)" />
          <XAxis
            dataKey="month"
            tickFormatter={formatShortMonth}
            stroke="var(--axis)"
            tick={{ fill: 'var(--text-secondary)', fontSize: 12 }}
            tickLine={false}
          />
          <YAxis
            tickFormatter={formatAxisMoney}
            axisLine={false}
            tick={{ fill: 'var(--text-secondary)', fontSize: 12 }}
            tickLine={false}
          />
          <Tooltip content={<TrendTooltip />} cursor={{ fill: 'var(--hover)' }} />
          <Legend formatter={(name) => <span className="legend-label">{name}</span>} />
          {SERIES.map(({ key, name, color }) => (
            <Bar
              key={key}
              dataKey={key}
              name={name}
              fill={color}
              maxBarSize={24}
              radius={[4, 4, 0, 0]}
              isAnimationActive={false}
            />
          ))}
        </BarChart>
      </ResponsiveContainer>
      <details>
        <summary>Show as a table</summary>
        <table>
          <thead>
            <tr>
              <th>Month</th>
              {SERIES.map(({ key, name }) => (
                <th key={key} className="number">
                  {name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {trend.map((row) => (
              <tr key={row.month}>
                <td>{formatMonth(row.month)}</td>
                {SERIES.map(({ key }) => (
                  <td key={key} className="number">
                    {formatMoney(row[key])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </>
  )
}

function TrendTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null
  return (
    <div className="tooltip">
      <div>{formatMonth(label)}</div>
      {payload.map(({ dataKey, name, value, color }) => (
        <div key={dataKey} className="tooltip-row">
          <span className="line-key" style={{ background: color }} />
          <strong>{formatMoney(value)}</strong> {name}
        </div>
      ))}
    </div>
  )
}
