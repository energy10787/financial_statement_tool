import { useCallback, useEffect, useState } from 'react'
import { getAccounts, getDashboard, getStatements } from './api.js'
import CategoryBars from './components/CategoryBars.jsx'
import Filters from './components/Filters.jsx'
import Statements from './components/Statements.jsx'
import StatTiles from './components/StatTiles.jsx'
import Transactions from './components/Transactions.jsx'
import TrendChart from './components/TrendChart.jsx'
import { formatMonth } from './format.js'

const NO_TOTALS = { income_cents: 0, spending_cents: 0 }

export default function App() {
  const [filters, setFilters] = useState({ month: '', accountId: '' })
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [refreshCount, setRefreshCount] = useState(0)
  const refresh = useCallback(() => setRefreshCount((count) => count + 1), [])

  useEffect(() => {
    // Ignore a slow response if the filters changed while it was loading.
    let current = true
    Promise.all([getStatements(), getAccounts(), getDashboard(filters)])
      .then(([statements, accounts, dashboard]) => {
        if (!current) return
        // Deleting an account's last statement also removes the account.
        if (filters.accountId && !accounts.some(({ id }) => String(id) === filters.accountId)) {
          setFilters({ ...filters, accountId: '' })
          return
        }
        setData({ statements, accounts, dashboard })
        setError(null)
      })
      .catch((reason) => current && setError(reason.message))
    return () => {
      current = false
    }
  }, [filters, refreshCount])

  const dashboard = data?.dashboard
  const monthSuffix = dashboard?.month ? `, ${formatMonth(dashboard.month)}` : ''
  const accountsById = new Map(data?.accounts.map((account) => [account.id, account]))

  return (
    <main>
      <h1>Budget dashboard</h1>
      {error && (
        <p className="error" role="alert">
          {error} <button onClick={refresh}>Try again</button>
        </p>
      )}
      {data && (
        <>
          {data.accounts.length > 0 && (
            <Filters
              filters={filters}
              onChange={setFilters}
              accounts={data.accounts}
              dashboard={dashboard}
            />
          )}
          <StatTiles totals={dashboard.totals ?? NO_TOTALS} />
          <div className="charts">
            <section className="card">
              <h2>Income and spending by month</h2>
              <TrendChart trend={dashboard.trend} />
            </section>
            <section className="card">
              <h2>Spending by category{monthSuffix}</h2>
              <CategoryBars categories={dashboard.categories} />
            </section>
          </div>
          <Statements
            statements={data.statements}
            accountsById={accountsById}
            onChanged={refresh}
          />
          <section className="card">
            <h2>Transactions{monthSuffix}</h2>
            <Transactions transactions={dashboard.transactions} accountsById={accountsById} />
          </section>
        </>
      )}
    </main>
  )
}
