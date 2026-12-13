import { useState } from 'react'
import { setCategory } from '../api.js'
import { formatAccount, formatDate, formatMoney } from '../format.js'
import Icon from './Icon.jsx'
import { Amount } from './Overview.jsx'
import Table from './Table.jsx'

export default function Transactions({
  transactions,
  categories,
  accountsById,
  category,
  onCategoryChange,
  onChanged,
}) {
  const [search, setSearch] = useState('')
  const [message, setMessage] = useState('')

  async function change(transaction, newCategory) {
    try {
      const { transactions_changed: count } = await setCategory(transaction.id, newCategory)
      const others = count > 1 ? ` and ${count - 1} more from the same merchant` : ''
      setMessage(`Moved “${transaction.description}”${others} to ${newCategory}.`)
      onChanged()
    } catch (error) {
      setMessage(`The category was not changed. ${error.message}`)
    }
  }

  const shown = transactions.filter(
    (item) =>
      (!category || item.category === category) &&
      item.description.toLowerCase().includes(search.trim().toLowerCase()),
  )
  const sum = (items) => items.reduce((total, item) => total + item.amount_cents, 0)
  const moneyIn = sum(shown.filter((item) => item.amount_cents > 0))
  const moneyOut = -sum(shown.filter((item) => item.amount_cents < 0))

  return (
    <section className="card">
      <div className="toolbar">
        <label className="search">
          <Icon name="search" size={16} />
          <input
            type="search"
            placeholder="Search descriptions"
            aria-label="Search descriptions"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </label>
        <select
          aria-label="Category"
          value={category}
          onChange={(event) => onCategoryChange(event.target.value)}
        >
          <option value="">All categories</option>
          {categories.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
        <p className="totals">
          <span>
            {shown.length} {shown.length === 1 ? 'transaction' : 'transactions'}
          </span>
          <span>
            In <strong>{formatMoney(moneyIn)}</strong>
          </span>
          <span>
            Out <strong>{formatMoney(moneyOut)}</strong>
          </span>
        </p>
      </div>
      <p className="muted" role="status">
        {message || 'Changing a category applies to every transaction from the same merchant.'}
      </p>
      <Table
        empty={transactions.length === 0 ? 'No transactions yet.' : 'No transactions match.'}
        headings={['Date', 'Description', 'Category', 'Account', '#Amount']}
        rows={shown.map((item) => ({
          key: item.id,
          cells: [
            formatDate(item.date),
            item.description,
            <select
              className="chip"
              aria-label={`Category of ${item.description}`}
              value={item.category}
              onChange={(event) => change(item, event.target.value)}
            >
              {categories.map((name) => (
                <option key={name}>{name}</option>
              ))}
            </select>,
            <span className="muted">{formatAccount(accountsById.get(item.account_id))}</span>,
            <Amount cents={item.amount_cents} />,
          ],
        }))}
      />
    </section>
  )
}
