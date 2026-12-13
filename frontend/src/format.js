const money = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })
const axisMoney = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  maximumFractionDigits: 0,
})

export const formatMoney = (cents) => money.format(cents / 100)
export const formatShare = (share) =>
  share.toLocaleString('en-US', { style: 'percent', maximumFractionDigits: 0 })
export const formatPrice = (dollars) => money.format(dollars)
export const formatQuantity = (quantity) =>
  quantity.toLocaleString('en-US', { maximumFractionDigits: 4 })
export const formatAxisMoney = (cents) => axisMoney.format(cents / 100)

// Parsed as local time, because new Date('2026-11-01') is UTC and can show October 31.
function localDate(isoDate) {
  const [year, month, day = 1] = isoDate.split('-').map(Number)
  return new Date(year, month - 1, day)
}

export const toTime = (isoDate) => localDate(isoDate).getTime()

export const formatDate = (isoDate) =>
  localDate(isoDate).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
export const formatFullDate = (isoDate) =>
  localDate(isoDate).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
export const formatMonth = (month) =>
  localDate(month).toLocaleDateString('en-US', { month: 'long', year: 'numeric' })
export const formatShortMonth = (month) =>
  localDate(month).toLocaleDateString('en-US', { month: 'short', year: '2-digit' })

const ACCOUNT_TYPES = { checking: 'Checking', savings: 'Savings', credit_card: 'Credit card', investment: 'Investment' }

export const formatAccount = (account) =>
  [account.institution, ACCOUNT_TYPES[account.account_type], account.last4 && `••${account.last4}`]
    .filter(Boolean)
    .join(' ')
