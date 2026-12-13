import { useState } from 'react'
import { setCategory } from '../api.js'
import { formatAccount, formatDate, formatMoney } from '../format.js'

export default function Transactions({ transactions, categories, accountsById, onChanged }) {
  const [message, setMessage] = useState('')

  async function change(transaction, category) {
    try {
      const { transactions_changed: count } = await setCategory(transaction.id, category)
      const others = count > 1 ? ` and ${count - 1} more from the same merchant` : ''
      setMessage(`Moved “${transaction.description}”${others} to ${category}.`)
      onChanged()
    } catch (error) {
      setMessage(`The category was not changed. ${error.message}`)
    }
  }

  return (
    <>
      <p className="muted" role="status">
        {message || 'Changing a category applies to every transaction from the same merchant.'}
      </p>
      {transactions.length === 0 ? (
        <p className="muted">No transactions yet.</p>
      ) : (
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Date</th>
                <th>Description</th>
                <th>Category</th>
                <th>Account</th>
                <th className="number">Amount</th>
              </tr>
            </thead>
            <tbody>
              {transactions.map((transaction) => (
                <tr key={transaction.id}>
                  <td>{formatDate(transaction.date)}</td>
                  <td>{transaction.description}</td>
                  <td>
                    <select
                      aria-label={`Category of ${transaction.description}`}
                      value={transaction.category}
                      onChange={(event) => change(transaction, event.target.value)}
                    >
                      {categories.map((category) => (
                        <option key={category}>{category}</option>
                      ))}
                    </select>
                  </td>
                  <td>{formatAccount(accountsById.get(transaction.account_id))}</td>
                  <td className="number">{formatMoney(transaction.amount_cents)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
