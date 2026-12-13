import { useState } from 'react'
import { deleteAllStatements, deleteStatement, retryStatement, uploadStatement } from '../api.js'
import { formatAccount, formatPeriod } from '../format.js'
import Diagnosis from './Diagnosis.jsx'
import Icon from './Icon.jsx'
import Table from './Table.jsx'

const STATUS_LABELS = {
  parsed: 'Imported',
  needs_review: 'Needs review',
  unsupported: 'Not recognized',
  failed: 'Failed',
}

export default function Statements({ statements, accountsById, onChanged }) {
  const [busy, setBusy] = useState(false)
  const [problems, setProblems] = useState([])
  const [dragging, setDragging] = useState(false)
  const [diagnosed, setDiagnosed] = useState(null)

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

  const upload = (files) =>
    run(files.map((file) => ({ label: file.name, action: () => uploadStatement(file) })))

  function handleFiles(event) {
    const files = [...event.target.files]
    event.target.value = '' // lets the same file be chosen again
    upload(files)
  }

  function handleDrop(event) {
    event.preventDefault()
    setDragging(false)
    if (!busy) upload([...event.dataTransfer.files])
  }

  function handleDelete({ id, filename }) {
    if (window.confirm(`Delete ${filename} and its transactions from the dashboard?`)) {
      run([{ label: filename, action: () => deleteStatement(id) }])
    }
  }

  function handleClear() {
    const count = statements.length
    const confirmed = window.confirm(
      `Delete ${count === 1 ? 'the only statement' : `all ${count} statements`} and everything ` +
        'read from them? This cannot be undone. The PDF files you added them from are not ' +
        'deleted, and the categories you chose are remembered.',
    )
    if (confirmed) run([{ label: 'Clear all', action: deleteAllStatements }])
  }

  const retry = ({ id, filename }) =>
    run([{ label: filename, action: () => retryStatement(id) }])

  // Statements that need attention come first. The sort keeps the order of the others.
  const sorted = statements.toSorted(
    (a, b) => (a.status === 'parsed') - (b.status === 'parsed'),
  )

  return (
    <>
      <label
        className={`card dropzone${dragging ? ' dragging' : ''}`}
        onDragOver={(event) => {
          event.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
      >
        <Icon name="upload" size={24} />
        <span>
          <strong>{busy ? 'Reading statements…' : 'Drop PDF statements here'}</strong>
          <span className="muted">Files stay on this computer.</span>
        </span>
        <span className="button primary">Choose files</span>
        <input type="file" accept="application/pdf" multiple disabled={busy} onChange={handleFiles} />
      </label>
      {problems.map((problem) => (
        <p className="error" role="alert" key={problem}>
          {problem}
        </p>
      ))}
      <section className="card">
        <div className="card-header">
          <h2>Added statements</h2>
          {statements.length > 0 && (
            <button className="danger" disabled={busy} onClick={handleClear}>
              Clear all
            </button>
          )}
        </div>
        <Table
          empty="No statements yet."
          headings={['File', 'Account', 'Period', 'Status', 'Actions']}
          rows={sorted.map((statement) => ({
            key: statement.id,
            cells: [
              statement.filename,
              statement.account_ids.length === 0
                ? 'Unknown'
                : statement.account_ids.map((id) => (
                    <div key={id}>{formatAccount(accountsById.get(id))}</div>
                  )),
              statement.period_start &&
                formatPeriod(statement.period_start, statement.period_end),
              <>
                <Status status={statement.status} />
                {statement.message && <div className="muted">{statement.message}</div>}
              </>,
              <div className="actions">
                {statement.status !== 'parsed' && (
                  <>
                    <button onClick={() => setDiagnosed(statement)}>Details</button>
                    <button disabled={busy} onClick={() => retry(statement)}>
                      Retry
                    </button>
                  </>
                )}
                <button disabled={busy} onClick={() => handleDelete(statement)}>
                  Delete
                </button>
              </div>,
            ],
          }))}
        />
      </section>
      {diagnosed && <Diagnosis statement={diagnosed} onClose={() => setDiagnosed(null)} />}
    </>
  )
}

const Status = ({ status }) => (
  <span className={`status ${status}`}>
    <Icon name={status === 'parsed' ? 'check' : 'alert'} size={14} />
    {STATUS_LABELS[status]}
  </span>
)
