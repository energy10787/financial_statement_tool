import { formatAccount, formatMonth } from '../format.js'

export default function Filters({ filters, onChange, accounts, dashboard }) {
  return (
    <div className="filters">
      <label>
        Month
        <select
          value={dashboard.month ?? ''}
          onChange={(event) => onChange({ ...filters, month: event.target.value })}
        >
          {dashboard.available_months.map((month) => (
            <option key={month} value={month}>
              {formatMonth(month)}
            </option>
          ))}
        </select>
      </label>
      <label>
        Account
        <select
          value={filters.accountId}
          onChange={(event) => onChange({ ...filters, accountId: event.target.value })}
        >
          <option value="">All accounts</option>
          {accounts.map((account) => (
            <option key={account.id} value={account.id}>
              {formatAccount(account)}
            </option>
          ))}
        </select>
      </label>
    </div>
  )
}
