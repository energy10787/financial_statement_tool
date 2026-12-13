import { formatDate, formatMoney, formatMonth, formatShare, formatSigned } from '../format.js'
import CategoryBars from './CategoryBars.jsx'
import Icon from './Icon.jsx'
import StatTiles from './StatTiles.jsx'
import Table from './Table.jsx'
import TrendChart from './TrendChart.jsx'

const NO_TOTALS = { income_cents: 0, spending_cents: 0 }
const RECENT_COUNT = 6

export default function Overview({ dashboard, reviewCount, onShowCategory }) {
  const { month, trend, categories, transactions } = dashboard
  const totals = dashboard.totals ?? NO_TOTALS
  const leftOver = totals.income_cents - totals.spending_cents
  const before = trend[trend.findIndex((item) => item.month === month) - 1]
  const compare = (key) => before && `${formatMoney(before[key])} in ${formatMonth(before.month)}`
  const uncategorized = transactions.filter(
    (item) => item.category === 'Uncategorized' && item.amount_cents < 0,
  ).length

  return (
    <>
      <StatTiles
        tiles={[
          {
            label: 'Left over',
            value: formatMoney(leftOver),
            tone: leftOver < 0 ? 'bad' : undefined,
            note:
              totals.income_cents > 0
                ? `${formatShare(leftOver / totals.income_cents)} of income`
                : 'No income this month',
          },
          { label: 'Income', value: formatMoney(totals.income_cents), note: compare('income_cents') },
          {
            label: 'Spending',
            value: formatMoney(totals.spending_cents),
            note: compare('spending_cents'),
          },
        ]}
      />
      {uncategorized > 0 && (
        <Notice action="Choose categories" onClick={() => onShowCategory('Uncategorized')}>
          {uncategorized} {uncategorized === 1 ? 'transaction has' : 'transactions have'} no category
          this month.
        </Notice>
      )}
      {reviewCount > 0 && (
        <Notice action="Review" onClick={() => (window.location.hash = 'statements')}>
          {reviewCount} {reviewCount === 1 ? 'statement needs' : 'statements need'} your attention.
        </Notice>
      )}
      <div className="columns">
        <div className="stack">
          <section className="card">
            <h2>Cash flow</h2>
            <TrendChart trend={trend} />
          </section>
          <section className="card">
            <div className="card-header">
              <h2>Recent transactions</h2>
              <a href="#transactions" onClick={() => onShowCategory('')}>
                View all
              </a>
            </div>
            <Table
              empty="No transactions yet."
              headings={['Date', 'Description', 'Category', '#Amount']}
              rows={transactions.slice(0, RECENT_COUNT).map((item) => ({
                key: item.id,
                cells: [
                  formatDate(item.date),
                  item.description,
                  <span className="chip">{item.category}</span>,
                  <Amount cents={item.amount_cents} />,
                ],
              }))}
            />
          </section>
        </div>
        <section className="card">
          <h2>Where your money went</h2>
          <CategoryBars categories={categories} onSelect={onShowCategory} />
        </section>
      </div>
    </>
  )
}

export const Amount = ({ cents }) => (
  <span className={cents > 0 ? 'good' : undefined}>{formatSigned(cents)}</span>
)

function Notice({ children, action, onClick }) {
  return (
    <div className="notice">
      <Icon name="alert" />
      <span>{children}</span>
      <button onClick={onClick}>{action}</button>
    </div>
  )
}
