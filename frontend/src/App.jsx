import { useCallback, useEffect, useState } from 'react'
import { getAccounts, getCategories, getDashboard, getStatements } from './api.js'
import Filters from './components/Filters.jsx'
import Investments from './components/Investments.jsx'
import Overview from './components/Overview.jsx'
import PageHeader from './components/PageHeader.jsx'
import Sidebar from './components/Sidebar.jsx'
import Statements from './components/Statements.jsx'
import Transactions from './components/Transactions.jsx'

const PAGES = [
  { id: 'overview', label: 'Overview' },
  { id: 'transactions', label: 'Transactions' },
  { id: 'investments', label: 'Investments' },
  { id: 'statements', label: 'Statements' },
]

// The page is in the address, so that reloading and the Back button keep working.
function usePage() {
  const read = () => PAGES.find(({ id }) => `#${id}` === window.location.hash) ?? PAGES[0]
  const [page, setPage] = useState(read)
  useEffect(() => {
    const update = () => {
      setPage(read())
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', update)
    return () => window.removeEventListener('hashchange', update)
  }, [])
  return page
}

export default function App() {
  const page = usePage()
  const [filters, setFilters] = useState({ month: '', accountId: '' })
  const [category, setCategory] = useState('')
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [refreshCount, setRefreshCount] = useState(0)
  const refresh = useCallback(() => setRefreshCount((count) => count + 1), [])

  useEffect(() => {
    // Ignore a slow response if the filters changed while it was loading.
    let current = true
    Promise.all([getStatements(), getAccounts(), getDashboard(filters), getCategories()])
      .then(([statements, accounts, dashboard, categories]) => {
        if (!current) return
        // Deleting an account's last statement also removes the account.
        if (filters.accountId && !accounts.some(({ id }) => String(id) === filters.accountId)) {
          setFilters({ ...filters, accountId: '' })
          return
        }
        setData({ statements, accounts, dashboard, categories })
        setError(null)
      })
      .catch((reason) => current && setError(reason.message))
    return () => {
      current = false
    }
  }, [filters, refreshCount])

  function showCategory(name) {
    setCategory(name)
    window.location.hash = 'transactions'
  }

  const accountsById = new Map(data?.accounts.map((account) => [account.id, account]))
  const reviewCount = data?.statements.filter(({ status }) => status !== 'parsed').length ?? 0
  const isEmpty = data?.statements.length === 0
  const usesFilters = page.id === 'overview' || page.id === 'transactions'

  return (
    <div className="app">
      <Sidebar
        current={page.id}
        pages={PAGES.map((item) =>
          item.id === 'statements' ? { ...item, badge: reviewCount } : item,
        )}
      />
      <main>
        {/* Investments has its own filter, so it also has its own header. */}
        {(page.id !== 'investments' || isEmpty) && (
          <PageHeader title={page.label}>
            {usesFilters && data?.accounts.length > 0 && (
              <Filters
                filters={filters}
                onChange={setFilters}
                accounts={data.accounts}
                dashboard={data.dashboard}
              />
            )}
          </PageHeader>
        )}
        {error && (
          <p className="error" role="alert">
            {error} <button onClick={refresh}>Try again</button>
          </p>
        )}
        {data && isEmpty && page.id !== 'statements' && (
          <section className="card empty">
            <h2>Add your first statement</h2>
            <p className="muted">
              Upload PDF statements from your bank, credit card or brokerage to see your money here.
            </p>
            <a className="button primary" href="#statements">
              Add statements
            </a>
          </section>
        )}
        {data && !isEmpty && page.id === 'overview' && (
          <Overview
            dashboard={data.dashboard}
            reviewCount={reviewCount}
            onShowCategory={showCategory}
          />
        )}
        {data && !isEmpty && page.id === 'transactions' && (
          <Transactions
            transactions={data.dashboard.transactions}
            categories={data.categories}
            accountsById={accountsById}
            category={category}
            onCategoryChange={setCategory}
            onChanged={refresh}
          />
        )}
        {data && !isEmpty && page.id === 'investments' && (
          <Investments accountsById={accountsById} refreshCount={refreshCount} />
        )}
        {data && page.id === 'statements' && (
          <Statements
            statements={data.statements}
            accountsById={accountsById}
            onChanged={refresh}
          />
        )}
      </main>
    </div>
  )
}
