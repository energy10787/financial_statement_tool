import { formatAccount, formatDate, formatMoney } from '../format.js'

export default function Transactions({ transactions, accountsById }) {
  if (transactions.length === 0) return <p className="muted">No transactions yet.</p>
  return (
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
              <td>{transaction.category}</td>
              <td>{formatAccount(accountsById.get(transaction.account_id))}</td>
              <td className="number">{formatMoney(transaction.amount_cents)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
