import { useState } from 'react'
import { formatDate, formatMoney, formatMonth, formatSigned } from '../format.js'
import Table from './Table.jsx'

const VIEWS = [
  { id: 'in_month', label: 'Month' },
  { id: 'year_to_date', label: 'Year to date' },
]

const tone = (cents) => (cents > 0 ? 'good' : cents < 0 ? 'bad' : undefined)
export const Gain = ({ cents }) => <span className={tone(cents)}>{formatSigned(cents)}</span>

export default function Gains({ periods, accounts, selectedId }) {
  const [view, setView] = useState('in_month')
  const [month, setMonth] = useState('')
  if (periods.length === 0) {
    return <p className="muted">No monthly or yearly figures yet.</p>
  }

  // The chosen month is gone if its last statement was deleted.
  const period = periods.find((item) => item.month === month) ?? periods[0]
  const isShown = (id) => !selectedId || String(id) === selectedId
  const items = period[view].filter((item) => isShown(item.account_id))
  const nameOf = (id) => accounts.find((account) => account.id === id)?.name
  const missing = accounts.filter(
    ({ id }) => isShown(id) && !items.some((item) => item.account_id === id),
  )
  const earlier = items.filter((item) => !item.end.startsWith(period.month))
  const sum = (key) => items.reduce((total, item) => total + item[key], 0)
  const isMonth = view === 'in_month'
  const monthName = formatMonth(period.month)

  const row = (key, name, dates, values) => ({
    key,
    cells: [
      name,
      dates,
      formatMoney(values.opening_cents),
      formatSigned(values.added_cents),
      <Gain cents={values.gain_cents} />,
      formatMoney(values.closing_cents),
    ],
  })
  const rows = items.map((item) =>
    row(
      item.account_id,
      nameOf(item.account_id),
      `${formatDate(item.start)} – ${formatDate(item.end)}`,
      item,
    ),
  )
  if (items.length > 1) {
    const keys = ['opening_cents', 'added_cents', 'gain_cents', 'closing_cents']
    const totals = Object.fromEntries(keys.map((key) => [key, sum(key)]))
    rows.push(row('total', <strong>Total</strong>, '', totals))
  }

  return (
    <>
      <div className="toolbar">
        <div className="segments" role="group" aria-label="Period">
          {VIEWS.map(({ id, label }) => (
            <button key={id} aria-pressed={view === id} onClick={() => setView(id)}>
              {label}
            </button>
          ))}
        </div>
        <select
          aria-label={isMonth ? 'Month' : 'Through'}
          value={period.month}
          onChange={(event) => setMonth(event.target.value)}
        >
          {periods.map((item) => (
            <option key={item.month} value={item.month}>
              {isMonth ? formatMonth(item.month) : `Through ${formatMonth(item.month)}`}
            </option>
          ))}
        </select>
      </div>
      {items.length > 0 && (
        <p className="headline">
          <strong>
            <Gain cents={sum('gain_cents')} />
          </strong>{' '}
          <span className="muted">
            {isMonth ? `in ${monthName}` : `in ${period.month.slice(0, 4)}, through ${monthName}`}
          </span>
        </p>
      )}
      {missing.length > 0 && (
        <p className="muted">
          Not included: {missing.map(({ name }) => name).join(', ')}.{' '}
          {isMonth
            ? `There is no statement for ${monthName}.`
            : 'Their statements so far do not show the whole year to date.'}
        </p>
      )}
      {earlier.length > 0 && (
        <p className="muted">
          Some accounts have no statement for {monthName}, so their figures end earlier.
        </p>
      )}
      <Table
        empty="No figures for this period."
        headings={['Account', 'Dates', '#Start', '#Added or withdrawn', '#Gain or loss', '#End']}
        rows={rows}
      />
    </>
  )
}
