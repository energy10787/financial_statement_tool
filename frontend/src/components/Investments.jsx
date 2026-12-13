import { useEffect, useState } from 'react'
import { getInvestments } from '../api.js'
import { formatAccount, formatFullDate, formatMoney, formatPrice, formatQuantity } from '../format.js'
import BalanceChart from './BalanceChart.jsx'

const KINDS = { cash: 'Cash', fund: 'Fund', etf: 'ETF', stock: 'Stock', other: 'Other' }

export default function Investments({ accountsById, refreshCount }) {
  const [accountId, setAccountId] = useState('')
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    let current = true
    getInvestments(accountId)
      .then((result) => {
        if (!current) return
        setData(result)
        setError(null)
      })
      .catch((reason) => current && setError(reason.message))
    return () => {
      current = false
    }
  }, [accountId, refreshCount])

  if (error) {
    return (
      <p className="error" role="alert">
        {error}
      </p>
    )
  }
  if (!data) return null

  const accountName = (id) => accountsById.has(id) && formatAccount(accountsById.get(id))
  const missingCost = data.holdings.some((item) => item.kind !== 'cash' && item.cost_cents === null)
  return (
    <>
      <div className="filters">
        <label>
          Account
          <select value={accountId} onChange={(event) => setAccountId(event.target.value)}>
            <option value="">All accounts</option>
            {data.accounts.map((account) => (
              <option key={account.account_id} value={account.account_id}>
                {accountName(account.account_id)}
              </option>
            ))}
          </select>
        </label>
      </div>
      <dl className="tiles">
        <Tile label="Total value" value={formatMoney(data.value_cents)} />
        <Tile label="Cost of shares held" value={formatMoney(data.cost_cents)} />
        <Tile label="Gain or loss on shares held" value={formatGain(data.gain_cents)} />
      </dl>
      {missingCost && (
        <p className="muted">
          Some statements do not show what the shares cost. Those holdings are left out of the cost
          and the gain.
        </p>
      )}
      <section className="card">
        <h2>Balance over time</h2>
        <BalanceChart
          history={data.history}
          accounts={data.accounts.map((account) => ({
            id: account.account_id,
            name: accountName(account.account_id),
          }))}
          selectedId={accountId}
        />
      </section>
      <section className="card">
        <h2>Accounts</h2>
        <Table
          empty="No holdings yet. Add a Fidelity or Vanguard statement."
          headings={['Account', 'As of', '#Value']}
          rows={data.accounts.map((item) => ({
            key: item.account_id,
            cells: [
              accountName(item.account_id),
              formatFullDate(item.as_of),
              formatMoney(item.value_cents),
            ],
          }))}
        />
      </section>
      <section className="card">
        <h2>Holdings</h2>
        <Table
          empty="No holdings yet."
          headings={['Name', 'Type', 'Account', '#Quantity', '#Price', '#Value', '#Cost', '#Gain or loss']}
          rows={data.holdings.map((item) => ({
            key: item.id,
            cells: [
              <Security item={item} />,
              KINDS[item.kind],
              accountName(item.account_id),
              formatQuantity(item.quantity),
              formatPrice(item.price),
              formatMoney(item.value_cents),
              item.cost_cents === null ? '–' : formatMoney(item.cost_cents),
              item.cost_cents === null ? '–' : formatGain(item.value_cents - item.cost_cents),
            ],
          }))}
        />
      </section>
      <section className="card">
        <h2>Bought and sold</h2>
        <Table
          empty="No trades yet."
          headings={['Date', 'Action', 'Name', 'Account', '#Quantity', '#Price', '#Amount']}
          rows={data.trades.map((item) => ({
            key: item.id,
            cells: [
              formatFullDate(item.date),
              item.action,
              <Security item={item} />,
              accountName(item.account_id),
              formatQuantity(item.quantity),
              item.price === null ? '–' : formatPrice(item.price),
              formatMoney(item.amount_cents),
            ],
          }))}
        />
      </section>
    </>
  )
}

const formatGain = (cents) => (cents > 0 ? '+' : '') + formatMoney(cents)

function Tile({ label, value }) {
  return (
    <div className="card">
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  )
}

function Security({ item }) {
  return (
    <>
      {item.symbol && <strong>{item.symbol} </strong>}
      {item.name}
    </>
  )
}

// A heading that starts with # marks a column of numbers.
function Table({ headings, rows, empty }) {
  if (rows.length === 0) return <p className="muted">{empty}</p>
  const classNames = headings.map((heading) => (heading.startsWith('#') ? 'number' : undefined))
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            {headings.map((heading, index) => (
              <th key={heading} className={classNames[index]}>
                {heading.replace('#', '')}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map(({ key, cells }) => (
            <tr key={key}>
              {cells.map((cell, index) => (
                <td key={headings[index]} className={classNames[index]}>
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
