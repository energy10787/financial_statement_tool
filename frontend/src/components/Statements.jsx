import { useState } from 'react'
import { deleteStatement, retryStatement, uploadStatement } from '../api.js'
import { formatAccount, formatDate } from '../format.js'

const STATUS_LABELS = {
  parsed: '✓ Imported',
  needs_review: '⚠ Needs review',
  unsupported: '? Not recognized',
  failed: '✕ Failed',
}

export default function Statements({ statements, accountsById, onChanged }) {
  const [busy, setBusy] = useState(false)
  const [problems, setProblems] = useState([])

  // Runs one at a time and keeps going, so one bad file does not stop the others.
  async function run(tasks) {
    setBusy(true)
    const failed = []
    for (const { label, action } of tasks) {
      try {
        await action()
      } catch (error) {
        failed.push(`${label}: ${error.message}`)
      }
    }
    setProblems(failed)
    setBusy(false)
    onChanged()
  }

  function handleFiles(event) {
    const files = [...event.target.files]
    event.target.value = '' // lets the same file be chosen again
    run(files.map((file) => ({ label: file.name, action: () => uploadStatement(file) })))
  }

  function handleDelete({ id, filename }) {
    if (window.confirm(`Delete ${filename} and its transactions from the dashboard?`)) {
      run([{ label: filename, action: () => deleteStatement(id) }])
    }
  }

  return (
    <section className="card">
      <h2>Statements</h2>
      <label className="upload">
        Add PDF statements
        <input type="file" accept="application/pdf" multiple disabled={busy} onChange={handleFiles} />
      </label>
      {problems.map((problem) => (
        <p className="error" role="alert" key={problem}>
          {problem}
        </p>
      ))}
      {statements.length === 0 ? (
        <p className="muted">No statements yet. Files stay on this computer.</p>
      ) : (
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>File</th>
                <th>Account</th>
                <th>Period</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {statements.map((statement) => (
                <tr key={statement.id}>
                  <td>{statement.filename}</td>
                  <td>
                    {statement.account_ids.length === 0 && 'Unknown'}
                    {statement.account_ids.map((id) => (
                      <div key={id}>{formatAccount(accountsById.get(id))}</div>
                    ))}
                  </td>
                  <td>
                    {statement.period_start &&
                      `${formatDate(statement.period_start)} to ${formatDate(statement.period_end)}`}
                  </td>
                  <td>
                    {STATUS_LABELS[statement.status]}
                    {statement.message && <div className="muted">{statement.message}</div>}
                  </td>
                  <td className="actions">
                    {statement.status !== 'parsed' && (
                      <button
                        disabled={busy}
                        onClick={() =>
                          run([
                            {
                              label: statement.filename,
                              action: () => retryStatement(statement.id),
                            },
                          ])
                        }
                      >
                        Retry
                      </button>
                    )}
                    <button disabled={busy} onClick={() => handleDelete(statement)}>
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
