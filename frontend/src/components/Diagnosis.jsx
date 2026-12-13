import { useEffect, useRef, useState } from 'react'
import { getDiagnosis, reportUrl } from '../api.js'
import { formatMoney } from '../format.js'
import Table from './Table.jsx'

export default function Diagnosis({ statement, onClose }) {
  const dialog = useRef(null)
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    dialog.current.showModal()
  }, [])
  useEffect(() => {
    let current = true
    getDiagnosis(statement.id)
      .then((result) => current && setData(result))
      .catch((reason) => current && setError(reason.message))
    return () => {
      current = false
    }
  }, [statement.id])

  return (
    <dialog ref={dialog} className="dialog" aria-labelledby="diagnosis-title" onClose={onClose}>
      <header>
        <h2 id="diagnosis-title">{statement.filename}</h2>
        <button onClick={() => dialog.current.close()}>Close</button>
      </header>
      {statement.message && <p>{statement.message}</p>}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {data && <Findings data={data} />}
      {data?.report && (
        <section>
          <h3>Report to share</h3>
          <p className="muted">
            This shows where things are printed, so that support for this layout can be added.
            Digits become 9, and letters become x except in common statement words. The lengths of
            names and amounts are still visible. Read it before you share it.
          </p>
          <pre tabIndex={0}>{data.report}</pre>
          <a className="button primary" href={reportUrl(statement.id)} download>
            Save report
          </a>
        </section>
      )}
    </dialog>
  )
}

function Findings({ data }) {
  const balance = (cents) => (cents === null ? 'Not found' : formatMoney(cents))
  return (
    <>
      <section>
        <h3>What was found</h3>
        <dl className="facts">
          <dt>Opening balance</dt>
          <dd>{balance(data.opening_balance_cents)}</dd>
          <dt>Closing balance</dt>
          <dd>{balance(data.closing_balance_cents)}</dd>
          <dt>Transactions</dt>
          <dd>{data.transaction_count}</dd>
        </dl>
      </section>
      {data.totals.length > 0 && (
        <section>
          <h3>Printed totals</h3>
          <Table
            headings={['Total', '#Printed', '#Transactions found', 'Result']}
            rows={data.totals.map(({ label, printed_cents: printed, read_cents: read }, index) => ({
              key: index,
              cells: [
                label,
                formatMoney(printed),
                formatMoney(read),
                printed === read ? (
                  <span className="status parsed">Matches</span>
                ) : (
                  <span className="status needs_review">
                    Off by {formatMoney(Math.abs(printed - read))}
                  </span>
                ),
              ],
            }))}
          />
        </section>
      )}
      {data.skipped_lines.length > 0 && (
        <section>
          <h3>Lines that could not be read</h3>
          <p className="muted">These look like transactions, but are not in the dashboard.</p>
          <Table
            headings={['Page', 'Line']}
            rows={data.skipped_lines.map(({ page, text }, index) => ({
              key: index,
              cells: [page, text],
            }))}
          />
        </section>
      )}
    </>
  )
}
