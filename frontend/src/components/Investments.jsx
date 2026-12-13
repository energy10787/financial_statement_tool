import { useEffect, useState } from 'react'
import { getInvestments } from '../api.js'
import {
  formatAccount,
  formatFullDate,
  formatMoney,
  formatPrice,
  formatQuantity,
  formatShare,
  formatSigned,
} from '../format.js'
import BalanceChart from './BalanceChart.jsx'
import Gains, { Gain } from './Gains.jsx'
import HoldingsPies from './HoldingsPies.jsx'
import PageHeader from './PageHeader.jsx'
import StatTiles from './StatTiles.jsx'
import Table from './Table.jsx'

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
  const accounts = data.accounts.map(({ account_id: id }) => ({ id, name: accountName(id) }))
  const missingCost = data.holdings.some((item) => item.kind !== 'cash' && item.cost_cents === null)
  return (
    <>
      <PageHeader title="Investments">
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
      </PageHeader>
      <StatTiles
        tiles={[
          {
            label: 'Total value',
            value: formatMoney(data.value_cents),
            note: `${data.holdings.length} holdings`,
          },
          {
            label: 'Gain since purchase',
            value: formatSigned(data.gain_cents),
            tone: tone(data.gain_cents),
            note: data.cost_cents > 0 && `${formatShare(data.gain_cents / data.cost_cents)} of cost`,
          },
          { label: 'Cost of shares held', value: formatMoney(data.cost_cents) },
        ]}
      />
      {missingCost && (
        <p className="muted">
          Some statements do not show what the shares cost. Those holdings are left out of the cost
          and the gain since purchase.
        </p>
      )}
      <section className="card">
        <h2>Gain or loss</h2>
        <Gains periods={data.gains} accounts={accounts} selectedId={accountId} />
      </section>
      <section className="card">
        <h2>Balance over time</h2>
        <BalanceChart
          history={data.history}
          accounts={accounts}
          selectedId={accountId}
        />
      </section>
      <section className="card">
        <h2>Breakdown by account</h2>
        <HoldingsPies
          accounts={data.accounts.map((item) => ({
            id: item.account_id,
            name: accountName(item.account_id),
            asOf: item.as_of,
          }))}
          holdings={data.holdings}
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
          headings={['Name', 'Type', 'Account', '#Quantity', '#Price', '#Value', '#Cost', '#Gain since purchase']}
          rows={data.holdings.map((item) => ({
            key: item.id,
            cells: [
              <Security item={item} />,
              <span className="chip">{KINDS[item.kind]}</span>,
              accountName(item.account_id),
              formatQuantity(item.quantity),
              formatPrice(item.price),
              formatMoney(item.value_cents),
              item.cost_cents === null ? '–' : formatMoney(item.cost_cents),
              item.cost_cents === null ? '–' : <Gain cents={item.value_cents - item.cost_cents} />,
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
              <span className="chip">{item.action}</span>,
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

const tone = (cents) => (cents > 0 ? 'good' : cents < 0 ? 'bad' : undefined)

function Security({ item }) {
  return (
    <>
      {item.symbol && <strong className="symbol">{item.symbol}</strong>}
      <span className={item.symbol ? 'muted' : undefined}>{item.name}</span>
    </>
  )
}
