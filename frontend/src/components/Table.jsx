// A heading that starts with # marks a column of numbers.
export default function Table({ headings, rows, empty }) {
  if (rows.length === 0) return <p className="muted">{empty}</p>
  const classNames = headings.map((heading) => (heading.startsWith('#') ? 'number' : undefined))
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            {headings.map((heading, index) => (
              <th key={heading} className={classNames[index]}>
                {heading.replace('#', '')}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map(({ key, cells }) => (
            <tr key={key}>
              {cells.map((cell, index) => (
                <td key={headings[index]} className={classNames[index]}>
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
